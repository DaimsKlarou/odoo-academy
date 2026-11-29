"""Moteur des labs sur Docker (identique en local avec Colima et sur la VM Oracle).

Pour chaque session :
- une base PostgreSQL clonée depuis la base modèle du lab, avec un rôle PostgreSQL qui ne voit que sa base (L4) ;
- un conteneur Odoo limité en CPU, mémoire et processus, sur le réseau interne sans Internet (L1, L2, L3) ;
- une route sur le proxy : http://<session>.labs.localhost:8090 en local.
La base PostgreSQL des labs n'est pas exposée : les commandes SQL passent par `docker exec`.
"""

import contextlib
import json
import logging
import re
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import docker
import httpx
from docker.errors import NotFound

from app.config import Settings
from app.labs.catalog import LabDefinition
from app.labs.odoo_client import OdooClient

logger = logging.getLogger("academy.labs")

SCRIPTS_DIR = Path(__file__).parent / "scripts"
NAME_PATTERN = re.compile(r"^(lab|tpl)_[a-z0-9_]+$")
LABEL = "academy.lab"

# Transfère au rôle de la session la propriété des objets de sa base (clonés depuis la base modèle).
OWNERSHIP_SQL = """
DO $$
DECLARE r record; target text := '{role}';
BEGIN
  EXECUTE format('ALTER SCHEMA public OWNER TO %I', target);
  FOR r IN
    SELECT n.nspname, c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'S')
      AND NOT (c.relkind = 'S' AND EXISTS (
        SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype IN ('a', 'i')))
  LOOP
    EXECUTE format('ALTER %s %I.%I OWNER TO %I',
      CASE r.relkind WHEN 'S' THEN 'SEQUENCE' WHEN 'v' THEN 'VIEW' WHEN 'm' THEN 'MATERIALIZED VIEW'
                     ELSE 'TABLE' END, r.nspname, r.relname, target);
  END LOOP;
  FOR r IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname = 'public' AND p.prokind IN ('f', 'p')
  LOOP
    EXECUTE format('ALTER ROUTINE %s OWNER TO %I', r.sig, target);
  END LOOP;
END $$;
"""


class LabError(Exception):
    """Erreur de démarrage ou d'arrêt d'un lab. Le message est destiné aux journaux, pas à l'apprenant."""


@dataclass
class StartedLab:
    url: str
    host: str
    secrets: dict


def host_for(name: str) -> str:
    # Les noms d'hôte n'acceptent pas le caractère « _ ».
    return f"{name.replace('_', '-')}.labs.localhost"


class DockerLabBackend:
    def __init__(self, settings: Settings) -> None:
        if not settings.labs_db_password:
            raise LabError("ACADEMY_LABS_DB_PASSWORD n'est pas configuré")
        self.settings = settings
        self.docker = docker.DockerClient(base_url=settings.docker_host) if settings.docker_host else docker.from_env()
        self._template_locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self._cluster_hardened = False

    def _harden_cluster(self) -> None:
        """Ferme les bases qu'un lab n'a pas à ouvrir (règle L4).

        La base « postgres » reste ouverte : Odoo s'y connecte au démarrage pour vérifier que sa base existe.
        Un rôle de lab n'y possède rien et les bases des autres labs restent fermées (REVOKE CONNECT).
        """
        if not self._cluster_hardened:
            self._psql("GRANT CONNECT ON DATABASE postgres TO PUBLIC")
            self._psql("REVOKE CONNECT ON DATABASE template1 FROM PUBLIC")
            self._cluster_hardened = True

    # --- PostgreSQL des labs -------------------------------------------------------------------------------

    def _psql(self, sql: str, database: str = "postgres") -> str:
        container = self.docker.containers.get(self.settings.labs_db_container)
        result = container.exec_run(
            ["psql", "-v", "ON_ERROR_STOP=1", "-U", self.settings.labs_db_admin, "-d", database, "-Atc", sql]
        )
        output = result.output.decode(errors="replace")
        if result.exit_code != 0:
            raise LabError(f"psql a échoué : {output[-500:]}")
        return output.strip()

    def _database_exists(self, name: str) -> bool:
        self._check_name(name)
        return self._psql(f"SELECT 1 FROM pg_database WHERE datname = '{name}'") == "1"  # noqa: S608 (nom validé)

    @staticmethod
    def _check_name(name: str) -> None:
        # Les noms sont générés par l'API ; on refuse tout de même tout caractère inattendu avant de les
        # insérer dans une commande SQL.
        if not NAME_PATTERN.match(name):
            raise LabError(f"Nom de base invalide : {name!r}")

    # --- Conteneurs Odoo -----------------------------------------------------------------------------------

    def _run_odoo_once(self, args: str, env: dict[str, str], mounts: dict[str, dict] | None = None) -> str:
        """Lance une commande Odoo dans un conteneur éphémère et renvoie sa sortie."""
        command = f'odoo {args} --db_host="$HOST" --db_user="$USER" --db_password="$PASSWORD"'
        container = self.docker.containers.run(
            self.settings.labs_image,
            entrypoint=["/bin/sh", "-c"],
            command=[command],
            environment={"HOST": self.settings.labs_db_container, **env},
            network=self.settings.labs_network,
            volumes=mounts or {},
            mem_limit="1500m",
            detach=True,
        )
        try:
            status = container.wait(timeout=900)
            output = container.logs().decode(errors="replace")
        finally:
            container.remove(force=True)
        if status.get("StatusCode") != 0:
            raise LabError(f"Commande Odoo en échec ({args.split()[0]}) : {output[-800:]}")
        return output

    def _admin_env(self) -> dict[str, str]:
        return {"USER": self.settings.labs_db_admin, "PASSWORD": self.settings.labs_db_password}

    def _template_lock(self, lab_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._template_locks.setdefault(lab_id, threading.Lock())

    def ensure_template(self, lab: LabDefinition) -> str:
        """Construit la base modèle du lab (modules installés + état initial du client) si elle manque."""
        template = lab.template_name
        with self._template_lock(lab.id):
            if self._database_exists(template):
                return template
            build = f"{template}_build"
            self._psql(f'DROP DATABASE IF EXISTS "{build}" WITH (FORCE)')
            logger.info("Construction de la base modèle %s", template)
            self._run_odoo_once(
                f"-d {build} -i {','.join(lab.odoo_modules)} --without-demo --stop-after-init --log-level=warn",
                self._admin_env(),
            )
            self._run_odoo_once(
                f"shell -d {build} --no-http --log-level=warn < /lab/seed.py",
                self._admin_env(),
                {str(lab.directory): {"bind": "/lab", "mode": "ro"}},
            )
            self._psql(f'ALTER DATABASE "{build}" RENAME TO "{template}"')
            self._psql(f'ALTER DATABASE "{template}" WITH IS_TEMPLATE true')
            self._psql(f'REVOKE CONNECT ON DATABASE "{template}" FROM PUBLIC')
            self._drop_old_templates(lab, keep=template)
            return template

    def _drop_old_templates(self, lab: LabDefinition, keep: str) -> None:
        prefix = f"tpl_{lab.id.replace('-', '_')}_"
        self._check_name(prefix + "x")
        self._check_name(keep)
        # Expression régulière stricte (avec LIKE, « _ » serait un joker). Noms validés par NAME_PATTERN :
        # aucune donnée de l'apprenant dans cette requête.
        names = self._psql(
            f"SELECT datname FROM pg_database WHERE datname ~ '^{prefix}[0-9a-f]{{8}}$' AND datname <> '{keep}'"  # noqa: S608
        )
        for old in filter(None, names.splitlines()):
            self._check_name(old)
            self._psql(f'ALTER DATABASE "{old}" WITH IS_TEMPLATE false')
            self._psql(f'DROP DATABASE "{old}" WITH (FORCE)')

    # --- Cycle de vie d'une session ------------------------------------------------------------------------

    def start(self, lab: LabDefinition, name: str) -> StartedLab:
        self._check_name(name)
        self._harden_cluster()
        template = self.ensure_template(lab)
        role_password = secrets.token_urlsafe(24)  # caractères [A-Za-z0-9_-] : sûrs entre apostrophes
        self._psql(f"CREATE ROLE \"{name}\" LOGIN PASSWORD '{role_password}' NOSUPERUSER NOCREATEDB NOCREATEROLE")
        self._psql(f'CREATE DATABASE "{name}" WITH TEMPLATE "{template}" OWNER "{name}"')
        self._psql(f'REVOKE CONNECT ON DATABASE "{name}" FROM PUBLIC')
        self._psql(OWNERSHIP_SQL.format(role=name), database=name)

        lab_env = {"USER": name, "PASSWORD": role_password}
        consultant_password = secrets.token_urlsafe(12)
        output = self._run_odoo_once(
            f"shell -d {name} --no-http --log-level=warn < /academy/personalize.py",
            {**lab_env, "LAB_CONSULTANT_PASSWORD": consultant_password, "LAB_KEY_USERS": ",".join(lab.api_key_users)},
            {str(SCRIPTS_DIR): {"bind": "/academy", "mode": "ro"}},
        )
        marker = next((line for line in output.splitlines() if line.startswith("ACADEMY_RESULT:")), None)
        if marker is None:
            raise LabError(f"Personnalisation du lab sans résultat : {output[-500:]}")
        api_keys = json.loads(marker.removeprefix("ACADEMY_RESULT:"))["api_keys"]

        self.docker.containers.run(
            self.settings.labs_image,
            name=name,
            entrypoint=["/bin/sh", "-c"],
            command=[
                f"odoo -d {name} --db-filter=^{name}$ --no-database-list --proxy-mode --workers=0 "
                f'--max-cron-threads=1 --http-port=8069 --db_host="$HOST" --db_user="$USER" --db_password="$PASSWORD"'
            ],
            environment={"HOST": self.settings.labs_db_container, **lab_env},
            network=self.settings.labs_network,
            labels={LABEL: name},
            # Redémarre avec Docker (mise en veille, redémarrage de la VM) : le travail de l'apprenant est conservé.
            restart_policy={"Name": "unless-stopped"},
            mem_limit=self.settings.labs_memory,
            nano_cpus=int(self.settings.labs_cpus * 1e9),
            pids_limit=512,
            security_opt=["no-new-privileges:true"],
            cap_drop=["ALL"],
            detach=True,
        )
        self.sync_proxy()
        host = host_for(name)
        self._wait_ready(host)
        return StartedLab(
            url=self.settings.labs_public_url_template.format(name=name.replace("_", "-")),
            host=host,
            secrets={"consultant": {"login": "consultant", "password": consultant_password}, "api_keys": api_keys},
        )

    def _wait_ready(self, host: str, timeout: float = 120) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                response = httpx.get(f"{self.settings.labs_proxy_url}/web/login", headers={"Host": host}, timeout=5)
                if response.status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(2)
        raise LabError(f"Le lab {host} n'a pas répondu dans les temps")

    def ensure_running(self, name: str) -> bool:
        """Vérifie qu'un lab tourne et le relance si son conteneur s'est arrêté (redémarrage de Docker).

        Renvoie False si le lab ne peut pas être récupéré (conteneur ou base disparus) : la session doit
        alors être close. Le proxy est rechargé, car il perd ses routes quand il redémarre.
        """
        self._check_name(name)
        try:
            container = self.docker.containers.get(name)
        except NotFound:
            return False
        if container.status == "running":
            self.sync_proxy()
            return True
        if not self._database_exists(name):
            return False
        container.start()
        self.sync_proxy()
        try:
            self._wait_ready(host_for(name), timeout=90)
        except LabError:
            return False
        return True

    def stop(self, name: str) -> None:
        self._check_name(name)
        with contextlib.suppress(NotFound):
            self.docker.containers.get(name).remove(force=True)
        self.sync_proxy()
        self._psql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        self._psql(f'DROP ROLE IF EXISTS "{name}"')

    def sync_proxy(self) -> None:
        """Recharge la configuration du proxy à partir des conteneurs de labs en cours d'exécution."""
        routes = [
            {
                "match": [{"host": [host_for(c.labels[LABEL])]}],
                "handle": [{"handler": "reverse_proxy", "upstreams": [{"dial": f"{c.labels[LABEL]}:8069"}]}],
                "terminal": True,
            }
            for c in self.docker.containers.list(filters={"label": LABEL})
        ]
        routes.append(
            {
                "handle": [
                    {"handler": "static_response", "status_code": 404, "body": "Ce lab est introuvable ou arrêté."}
                ]
            }
        )
        config = {
            "admin": {"listen": "0.0.0.0:2019"},
            "apps": {"http": {"servers": {"labs": {"listen": [":80"], "routes": routes}}}},
        }
        response = httpx.post(f"{self.settings.labs_proxy_admin_url}/load", json=config, timeout=10)
        if response.status_code >= 400:
            raise LabError(f"Mise à jour du proxy refusée : {response.text[:300]}")

    def client(self, name: str, api_key: str) -> OdooClient:
        return OdooClient(self.settings.labs_proxy_url, host_for(name), api_key)
