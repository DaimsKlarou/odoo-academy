"""Moteur des labs sur Docker (identique en local avec Colima et sur la VM Oracle).

Pour chaque session :
- une base PostgreSQL clonée depuis la base modèle du lab, avec un rôle PostgreSQL qui ne voit que sa base (L4) ;
- un conteneur Odoo limité en CPU, mémoire et processus, sur le réseau interne sans Internet (L1, L2, L3) ;
- une route sur le proxy : http://<session>.<labs_domain>:8090 en local (labs.academy.localhost).
La base PostgreSQL des labs n'est pas exposée : les commandes SQL passent par `docker exec`.
"""

import base64
import contextlib
import hashlib
import importlib.util
import io
import logging
import os
import re
import secrets
import tarfile
import threading
import time
from dataclasses import dataclass

import docker
import httpx
from docker.errors import APIError, NotFound

from app.config import Settings
from app.labs import workspace
from app.labs.catalog import LabDefinition
from app.labs.odoo_client import JsonRpcClient, OdooClient

logger = logging.getLogger("academy.labs")

# Formats de hachage d'Odoo (res_users.py : MIN_ROUNDS, KEY_CRYPT_CONTEXT, API_KEY_SIZE, INDEX_SIZE).
PASSWORD_ROUNDS = 600_000
API_KEY_ROUNDS = 6_000
API_KEY_SIZE = 20
API_KEY_INDEX_SIZE = 8
LOGIN_PATTERN = re.compile(r"^[a-z0-9._@-]+$")
# Langues de l'interface Odoo proposées aux apprenants (réglage « Langue d'Odoo dans les labs »). Les traductions
# françaises sont chargées dans chaque base modèle ; l'anglais est la langue native d'Odoo.
LAB_LANGS = ("fr_FR", "en_US")
DEFAULT_LAB_LANG = "fr_FR"
TEMPLATE_LANGS = ("fr_FR",)


def _ab64(raw: bytes) -> str:
    """Base64 « adaptée » de passlib : sans « = » final, « + » remplacé par « . »."""
    return base64.b64encode(raw).decode().rstrip("=").replace("+", ".")


def odoo_hash(secret: str, rounds: int) -> str:
    """Hachage au format passlib pbkdf2_sha512, celui qu'Odoo vérifie pour les mots de passe et les clés API."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha512", secret.encode(), salt, rounds)
    return f"$pbkdf2-sha512${rounds}${_ab64(salt)}${_ab64(digest)}"


def without_demo_flag(version: str) -> str:
    # Odoo 17 et 18 : l'option attend une valeur (sinon elle avale l'option suivante, ex. --stop-after-init).
    return "--without-demo" if version == "19" else "--without-demo=all"


def demo_flag(version: str, demo: bool) -> str:
    """Données de démonstration : Odoo 19 ne les charge que sur demande (--with-demo), 17 et 18 par défaut."""
    if not demo:
        return without_demo_flag(version)
    return "--with-demo" if version == "19" else ""


NAME_PATTERN = re.compile(r"^(lab|tpl)_[a-z0-9_]+$")
APPLY_TIMEOUT = 150  # secondes : durée maximale de l'installation d'un module de l'apprenant
LABEL = "academy.lab"
# Requête HTTP journalisée par Odoo : `werkzeug: 172.18.0.5 - - [06/Dec/2026 10:29:36] "GET /web/login HTTP/1.1" 200`.
REQUEST_LOG = re.compile(r'werkzeug: \S+ - - \[[^\]]+\] "[A-Z]+ (\S+) HTTP/[\d.]+"')
# Chemins qu'un onglet Odoo laissé ouvert continue d'appeler : ils ne comptent pas comme une activité.
QUIET_PATHS = ("/websocket", "/longpolling", "/bus/")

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


def host_for(name: str, domain: str = "labs.academy.localhost") -> str:
    # Les noms d'hôte n'acceptent pas le caractère « _ ».
    return f"{name.replace('_', '-')}.{domain}"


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

    def image_for(self, version: str) -> str:
        try:
            return self.settings.labs_images[version]
        except KeyError as exc:
            raise LabError(f"Aucune image de lab pour Odoo {version}") from exc

    def _run_odoo_once(
        self, version: str, args: str, env: dict[str, str], mounts: dict[str, dict] | None = None
    ) -> str:
        """Lance une commande Odoo dans un conteneur éphémère et renvoie sa sortie."""
        command = f'odoo {args} --db_host="$HOST" --db_user="$USER" --db_password="$PASSWORD"'
        container = self.docker.containers.run(
            self.image_for(version),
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
            # v=True : supprime aussi le volume anonyme /var/lib/odoo déclaré par l'image (sinon il s'accumule).
            container.remove(force=True, v=True)
        if status.get("StatusCode") != 0:
            raise LabError(f"Commande Odoo en échec ({args.split()[0]}) : {output[-800:]}")
        return output

    def _admin_env(self) -> dict[str, str]:
        return {"USER": self.settings.labs_db_admin, "PASSWORD": self.settings.labs_db_password}

    def _template_lock(self, lab_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._template_locks.setdefault(lab_id, threading.Lock())

    def ensure_template(self, lab: LabDefinition, version: str) -> str:
        """Construit la base modèle du lab pour une version d'Odoo (modules + état initial du client)."""
        if version not in lab.versions:
            raise LabError(f"Le lab {lab.id} n'existe pas en Odoo {version}")
        template = lab.template_name(version)
        with self._template_lock(template):
            if self._database_exists(template):
                return template
            build = f"{template}_build"
            self._psql(f'DROP DATABASE IF EXISTS "{build}" WITH (FORCE)')
            logger.info("Construction de la base modèle %s", template)
            if lab.pre_script is not None:
                # Avant les applications : base seule, puis script de préparation (ex. pays de la société de
                # démonstration). Les modules propres à un pays s'installent selon le pays des sociétés.
                self._run_odoo_once(
                    version,
                    f"-d {build} -i base {demo_flag(version, lab.demo)} --stop-after-init --log-level=warn",
                    self._admin_env(),
                )
                self._run_odoo_once(
                    version,
                    f"shell -d {build} --no-http --log-level=warn < /lab/{lab.pre_script.name}",
                    self._admin_env(),
                    {str(lab.pre_script.parent): {"bind": "/lab", "mode": "ro"}},
                )
            self._run_odoo_once(
                version,
                f"-d {build} -i {','.join(lab.odoo_modules)} {demo_flag(version, lab.demo)} "
                # Traductions chargées une fois dans la base modèle : chaque instance démarre ensuite dans la langue
                # choisie par l'apprenant (l'anglais est toujours présent).
                f"--load-language={','.join(TEMPLATE_LANGS)} --stop-after-init --log-level=warn",
                self._admin_env(),
            )
            if lab.seed_mode == "rpc" and lab.base_script is not None:
                # Profil partagé : données saines communes à tous les défis de ce jeu de modules.
                self._run_odoo_once(
                    version,
                    f"shell -d {build} --no-http --log-level=warn < /lab/{lab.base_script.name}",
                    self._admin_env(),
                    {str(lab.base_script.parent): {"bind": "/lab", "mode": "ro"}},
                )
            elif lab.seed_mode == "shell":
                self._run_odoo_once(
                    version,
                    f"shell -d {build} --no-http --log-level=warn < /lab/{lab.file_for('seed', version).name}",
                    self._admin_env(),
                    {str(lab.directory): {"bind": "/lab", "mode": "ro"}},
                )
            self._psql(f'ALTER DATABASE "{build}" RENAME TO "{template}"')
            self._psql(f'ALTER DATABASE "{template}" WITH IS_TEMPLATE true')
            self._psql(f'REVOKE CONNECT ON DATABASE "{template}" FROM PUBLIC')
            self._drop_old_templates(lab, version, keep=template)
            return template

    def _drop_old_templates(self, lab: LabDefinition, version: str, keep: str) -> None:
        prefix = lab.template_prefix(version)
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

    def start(
        self, lab: LabDefinition, name: str, version: str, on_phase=None, lang: str = DEFAULT_LAB_LANG
    ) -> StartedLab:
        """Démarre une session. `on_phase(phase)` signale l'étape en cours (affichée à l'apprenant).

        `lang` : langue de l'interface Odoo de l'apprenant (code Odoo, parmi LAB_LANGS).
        """
        if lang not in LAB_LANGS:
            raise LabError(f"Langue de lab inconnue : {lang!r}")
        self._check_name(name)
        self._harden_cluster()
        timings: dict[str, float] = {}
        clock = time.monotonic()

        def phase(label: str) -> None:
            nonlocal clock
            now = time.monotonic()
            timings[label] = now
            if on_phase:
                on_phase(label)
            clock = now

        if not self._database_exists(lab.template_name(version)):
            phase("modele")  # première utilisation de cette version du lab : plusieurs minutes
        template = self.ensure_template(lab, version)

        phase("copie")
        role_password = secrets.token_urlsafe(24)  # caractères [A-Za-z0-9_-] : sûrs entre apostrophes
        self._psql(f"CREATE ROLE \"{name}\" LOGIN PASSWORD '{role_password}' NOSUPERUSER NOCREATEDB NOCREATEROLE")
        self._psql(f'CREATE DATABASE "{name}" WITH TEMPLATE "{template}" OWNER "{name}"')
        self._psql(f'REVOKE CONNECT ON DATABASE "{name}" FROM PUBLIC')
        self._psql(OWNERSHIP_SQL.format(role=name), database=name)

        phase("personnalisation")
        consultant_password = secrets.token_urlsafe(12)
        api_keys = self._personalize(lab, name, version, consultant_password, lang)

        phase("demarrage")
        lab_env = {"USER": name, "PASSWORD": role_password}
        container = self.docker.containers.create(
            self.image_for(version),
            name=name,
            entrypoint=["/bin/sh", "-c"],
            command=[
                # « exec » : Odoo devient le processus 1 et reçoit SIGTERM. Sans lui, le shell l'ignore et Docker
                # attend tout le délai avant de tuer Odoo (15 s par lab à chaque mise en veille).
                f"exec odoo -d {name} --db-filter=^{name}$ --no-database-list --proxy-mode --workers=0 "
                f'--max-cron-threads=1 --http-port=8069 --db_host="$HOST" --db_user="$USER" --db_password="$PASSWORD"'
            ],
            environment={"HOST": self.settings.labs_db_container, **lab_env},
            network=self.settings.labs_network,
            labels={LABEL: name},
            # Pas de redémarrage automatique : après un redémarrage de Docker ou de la VM, l'API relance les labs
            # qui ont une session (reconcile). Un conteneur sans session ne doit jamais revenir tout seul.
            restart_policy={"Name": "no"},
            mem_limit=self.settings.labs_memory,
            nano_cpus=int(self.settings.labs_cpus * 1e9),
            pids_limit=512,
            security_opt=["no-new-privileges:true"],
            cap_drop=["ALL"],
        )
        if lab.workspace is not None and lab.workspace.starter_dir is not None:
            # Fichiers de départ de l'espace de code : posés avant le premier démarrage d'Odoo.
            starter = workspace.load_starter(lab.workspace.starter_dir, lab.workspace.modules)
            container.put_archive(workspace.ROOT, workspace.build_tar(starter))
        container.start()
        self.sync_proxy()
        host = host_for(name, self.settings.labs_domain)
        self._wait_ready(host)
        if lab.seed_mode == "rpc":
            phase("scenario")  # injection des anomalies du défi dans la base saine
            self._seed_by_rpc(lab, name, version, api_keys["__admin__"])
        phase("pret")
        steps = list(timings.items())
        logger.info(
            "Lab %s (%s, Odoo %s) prêt : %s",
            name,
            lab.id,
            version,
            ", ".join(f"{label} {steps[i + 1][1] - at:.1f} s" for i, (label, at) in enumerate(steps[:-1])),
        )
        return StartedLab(
            url=self.settings.labs_public_url_template.format(name=name.replace("_", "-")),
            host=host,
            secrets={
                "consultant": {"login": "consultant", "password": consultant_password},
                "api_keys": api_keys,
                "lang": lang,  # le correcteur lit Odoo dans la langue où l'apprenant travaille
            },
        )

    def _seed_by_rpc(self, lab: LabDefinition, name: str, version: str, admin_key: str) -> None:
        """Exécute seed.py du défi : `seed(odoo)` reçoit un client administrateur (JSON-2 ou JSON-RPC)."""
        spec = importlib.util.spec_from_file_location(
            f"academy_seed_{lab.id.replace('-', '_')}_{version}", lab.file_for("seed", version)
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # Anglais, comme avant la traduction des labs : les scénarios cherchent des enregistrements standard par nom.
        client = self.client(name, admin_key, version, lang="en_US")
        try:
            module.seed(client)
        finally:
            client.close()

    def _personalize(
        self, lab: LabDefinition, name: str, version: str, consultant_password: str, lang: str = DEFAULT_LAB_LANG
    ) -> dict[str, str]:
        """Rend la session unique (mot de passe du consultant, clés API du correcteur) par SQL direct.

        Évite de démarrer un Odoo complet pour quelques écritures (10 à 15 s gagnées). Les hachages suivent le
        format d'Odoo (passlib pbkdf2_sha512) : vérifié dans odoo/addons/base/models/res_users.py (17, 18, 19).
        """
        admin_id = self._psql(
            "SELECT res_id FROM ir_model_data WHERE module = 'base' AND name = 'user_admin'", database=name
        )
        # Toutes les valeurs ci-dessous sont produites par l'API (entiers, hachages, clés hexadécimales) :
        # aucune donnée de l'apprenant n'entre dans ces requêtes.
        statements = [
            f"UPDATE res_users SET login = 'consultant', "  # noqa: S608
            f"password = '{odoo_hash(consultant_password, PASSWORD_ROUNDS)}' WHERE id = {int(admin_id)}",
            # Langue de l'apprenant (validée par start parmi LAB_LANGS). La langue d'un utilisateur est celle de son
            # partenaire (res_users.lang est un champ lié à res_partner.lang).
            f"UPDATE res_partner SET lang = '{lang}' "  # noqa: S608
            f"WHERE id = (SELECT partner_id FROM res_users WHERE id = {int(admin_id)})",
            # Une base créée avec le français désactive l'anglais : sans les deux langues actives, Odoo ignorerait le
            # choix « English » (repli sur la seule langue installée) et l'apprenant ne pourrait pas en changer.
            "UPDATE res_lang SET active = true WHERE code IN ({})".format(", ".join(f"'{c}'" for c in LAB_LANGS)),  # noqa: S608
        ]
        # Pas de visites guidées dans les labs : l'onboarding interactif d'Odoo (19) lit la page parente de son cadre,
        # ce que le navigateur interdit (SecurityError répétée). Le champ n'existe pas en Odoo 17 : on le teste.
        statements.append(
            "DO $$ BEGIN IF EXISTS (SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'res_users' AND column_name = 'tour_enabled') THEN "
            "UPDATE res_users SET tour_enabled = false; END IF; END $$"
        )
        if lab.demo:
            # Les données de démonstration créent des comptes aux mots de passe connus (demo/demo, portal/portal) :
            # sans ce verrou, quiconque connaît l'adresse de l'instance pourrait s'y connecter.
            locked = odoo_hash(secrets.token_urlsafe(24), PASSWORD_ROUNDS)
            statements.append(
                f"UPDATE res_users SET password = '{locked}' "  # noqa: S608
                f"WHERE id <> {int(admin_id)} AND password IS NOT NULL"
            )
        keys: dict[str, str] = {}
        targets = [("__admin__", int(admin_id))]
        for login in lab.api_key_users:
            if not LOGIN_PATTERN.match(login):
                raise LabError(f"Identifiant d'utilisateur invalide dans le lab : {login!r}")
            user_id = self._psql(f"SELECT id FROM res_users WHERE login = '{login}'", database=name)  # noqa: S608
            if not user_id:
                raise LabError(f"Utilisateur {login} absent de la base du lab")
            targets.append((login, int(user_id)))
        for label, user_id in targets:
            key = os.urandom(API_KEY_SIZE).hex()
            keys[label] = key
            hashed = odoo_hash(key, API_KEY_ROUNDS)
            # Odoo 17 n'a pas de date d'expiration sur les clés API ; 18 et 19 en ont une.
            if version == "17":
                columns, values = "name, user_id, scope, key, index", f"'Correcteur Academy', {user_id}, NULL"
            else:
                columns = "name, user_id, scope, expiration_date, key, index"
                values = f"'Correcteur Academy', {user_id}, NULL, now() + interval '1 day'"
            statements.append(
                f"INSERT INTO res_users_apikeys ({columns}) "  # noqa: S608
                f"VALUES ({values}, '{hashed}', '{key[:API_KEY_INDEX_SIZE]}')"
            )
        self._psql("; ".join(statements), database=name)
        return keys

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
            self._wait_ready(host_for(name, self.settings.labs_domain), timeout=90)
        except LabError:
            return False
        return True

    def stop(self, name: str) -> None:
        """Supprime le conteneur, la base et le rôle du lab. Idempotent : peut être rejoué sans risque.

        La base et le rôle sont supprimés avant la mise à jour du proxy : un proxy injoignable ne doit pas
        laisser de base orpheline. Les routes du proxy se recalculent à chaque démarrage et arrêt suivants.
        """
        self._check_name(name)
        with contextlib.suppress(NotFound):
            self.docker.containers.get(name).remove(force=True, v=True)
        try:
            self._psql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
            self._psql(f'DROP ROLE IF EXISTS "{name}"')
        finally:
            try:
                self.sync_proxy()
            except Exception:  # noqa: BLE001 - le proxy est resynchronisé au prochain mouvement
                logger.warning("Proxy des labs injoignable après l'arrêt de %s", name)

    # --- Inventaire et veille (nettoyage automatique, capacité) --------------------------------------------

    def list_lab_containers(self) -> set[str]:
        """Noms de tous les conteneurs de labs, démarrés ou arrêtés."""
        return {c.labels[LABEL] for c in self.docker.containers.list(all=True, filters={"label": LABEL})}

    def list_lab_resources(self) -> set[str]:
        """Noms des bases et des rôles PostgreSQL de labs (les modèles « tpl_ » ne sont pas concernés)."""
        pattern = "^lab_[0-9a-f]{10}$"
        databases = self._psql(f"SELECT datname FROM pg_database WHERE datname ~ '{pattern}'")  # noqa: S608
        roles = self._psql(f"SELECT rolname FROM pg_roles WHERE rolname ~ '{pattern}'")  # noqa: S608
        return {name for name in (*databases.splitlines(), *roles.splitlines()) if name}

    def has_http_activity(self, name: str, since: float) -> bool:
        """Vrai si l'apprenant a fait au moins une requête (hors bus de messages) depuis `since` (epoch).

        Odoo journalise chaque requête HTTP (logger werkzeug) : c'est le signal d'activité réel, que la page
        de la plateforme soit ouverte ou non (le lab peut être ouvert dans un autre onglet).
        """
        self._check_name(name)
        try:
            raw = self.docker.containers.get(name).logs(since=int(since), tail=2000).decode(errors="replace")
        except (NotFound, APIError):
            return False
        return any(not path.startswith(QUIET_PATHS) for path in REQUEST_LOG.findall(raw))

    def hibernate(self, name: str) -> None:
        """Arrête le conteneur (mémoire libérée) et garde la base : `ensure_running` reprend le lab."""
        self._check_name(name)
        with contextlib.suppress(NotFound):
            self.docker.containers.get(name).stop(timeout=15)
        self.sync_proxy()

    def host_memory_mb(self) -> int:
        """Mémoire totale de la machine Docker (VM Colima en local, serveur en production)."""
        return int(self.docker.info()["MemTotal"]) // (1024 * 1024)

    def sync_proxy(self) -> None:
        """Recharge la configuration du proxy à partir des conteneurs de labs en cours d'exécution."""
        routes = [
            {
                "match": [{"host": [host_for(c.labels[LABEL], self.settings.labs_domain)]}],
                "handle": [
                    {
                        # Odoo interdit son intégration dans un cadre : on l'autorise uniquement pour la plateforme.
                        "handler": "headers",
                        "response": {
                            "deferred": True,
                            "delete": ["X-Frame-Options"],
                            "set": {
                                "Content-Security-Policy": [
                                    "frame-ancestors " + " ".join(self.settings.labs_frame_ancestors)
                                ]
                            },
                        },
                    },
                    {"handler": "reverse_proxy", "upstreams": [{"dial": f"{c.labels[LABEL]}:8069"}]},
                ],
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

    def logs(self, name: str, lines: int = 200) -> list[str]:
        """Dernières lignes du journal du serveur Odoo du lab (terminal du poste de travail)."""
        self._check_name(name)
        try:
            raw = self.docker.containers.get(name).logs(tail=lines).decode(errors="replace")
        except NotFound:
            return []
        except APIError as exc:
            # Lab arrêté pendant que le terminal lisait son journal : conteneur « dead or marked for removal ».
            if exc.status_code == 409:
                return []
            raise
        return raw.splitlines()[-lines:]

    # --- Espace de code : fichiers du module de l'apprenant et application des modifications -----------------

    def _exec(self, name: str, command: list[str]) -> tuple[int, str]:
        """Commande dans le conteneur du lab (sans shell : les arguments ne sont jamais interprétés)."""
        self._check_name(name)
        result = self.docker.containers.get(name).exec_run(command)
        return result.exit_code, (result.output or b"").decode(errors="replace")

    def workspace_list(self, name: str) -> list[workspace.WorkspaceFile]:
        """Fichiers de l'espace de code. Les liens, fichiers cachés et dossiers de cache ne sont pas listés."""
        code, output = self._exec(
            name, ["find", workspace.ROOT, "-name", "__pycache__", "-prune", "-o", "-type", "f", "-printf", r"%P\t%s\n"]
        )
        if code != 0:
            raise LabError(f"Liste des fichiers impossible : {output[-300:]}")
        files = []
        for line in output.splitlines():
            path, _, size = line.partition("\t")
            try:
                files.append(workspace.WorkspaceFile(workspace.validate_path(path), int(size)))
            except (workspace.WorkspaceError, ValueError):
                continue  # un fichier créé par le code de l'apprenant avec un nom hors règles : on ne l'expose pas
        return sorted(files, key=lambda f: f.path)[: workspace.MAX_LISTED]

    def workspace_read(self, name: str, path: str) -> bytes | None:
        """Contenu d'un fichier, ou None s'il n'existe pas (ou n'est pas un fichier ordinaire)."""
        self._check_name(name)
        workspace.validate_path(path)
        try:
            stream, _ = self.docker.containers.get(name).get_archive(f"{workspace.ROOT}/{path}")
        except NotFound:
            return None
        raw = io.BytesIO()
        for chunk in stream:
            raw.write(chunk)
            if raw.tell() > 2 * workspace.MAX_FILE_BYTES + 65536:
                raise workspace.WorkspaceError("Fichier trop volumineux pour l'éditeur.")
        raw.seek(0)
        with tarfile.open(fileobj=raw, mode="r") as archive:
            member = archive.next()
            if member is None or not member.isfile():
                return None
            if member.size > workspace.MAX_FILE_BYTES:
                raise workspace.WorkspaceError("Fichier trop volumineux pour l'éditeur.")
            return archive.extractfile(member).read()

    def workspace_write(self, name: str, path: str, data: bytes) -> None:
        self._check_name(name)
        workspace.validate_path(path)
        self.docker.containers.get(name).put_archive(workspace.ROOT, workspace.build_tar({path: data}))

    def workspace_delete(self, name: str, path: str) -> bool:
        self._check_name(name)
        workspace.validate_path(path)
        code, _ = self._exec(name, ["rm", "-f", "--", f"{workspace.ROOT}/{path}"])
        return code == 0

    def workspace_apply(self, name: str, modules: tuple[str, ...], version: str) -> workspace.ApplyOutcome:
        """Installe ou met à jour les modules du lab, puis redémarre Odoo avec le nouveau code.

        L'installation se fait dans un second processus Odoo, pendant que le serveur tourne : si le code de
        l'apprenant est faux (syntaxe, XML, dépendance), le serveur n'est pas touché et l'apprenant reçoit
        l'erreur. Le serveur ne redémarre que si l'installation a réussi.
        """
        self._check_name(name)
        if not modules or not all(workspace.MODULE_NAME.fullmatch(m) for m in modules):
            raise LabError(f"Modules invalides : {modules!r}")
        started = time.monotonic()
        lock = "/tmp/academy-apply.lock"  # noqa: S108 (dans le conteneur du lab, pas sur la machine hôte)
        # Verrou atomique dans le conteneur (valable avec plusieurs processus d'API) ; un verrou de plus de
        # 5 minutes, resté après un incident, est ignoré.
        self._exec(name, ["find", lock, "-maxdepth", "0", "-mmin", "+5", "-exec", "rmdir", "{}", "+"])
        code, _ = self._exec(name, ["mkdir", lock])
        if code != 0:
            raise workspace.WorkspaceBusy
        try:
            return self._apply_locked(name, modules, started)
        finally:
            self._exec(name, ["rmdir", lock])

    def _apply_locked(self, name: str, modules: tuple[str, ...], started: float) -> workspace.ApplyOutcome:
        def outcome(ok: bool, summary: str, output: list[str]) -> workspace.ApplyOutcome:
            return workspace.ApplyOutcome(ok, round(time.monotonic() - started, 1), summary, output)

        # Fichiers compilés d'une version précédente : ignorés par Python si la date et la taille du source
        # n'ont pas changé, ce qui ferait redémarrer Odoo avec l'ancien code.
        self._exec(
            name,
            ["find", workspace.ROOT, "-name", "__pycache__", "-type", "d", "-prune", "-exec", "rm", "-rf", "{}", "+"],
        )
        listing = ",".join(f"'{m}'" for m in modules)  # noms validés par MODULE_NAME
        states = self._psql(
            f"SELECT name || ':' || state FROM ir_module_module WHERE name IN ({listing})",  # noqa: S608
            database=name,
        )
        installed = {line.split(":")[0] for line in states.splitlines() if line.endswith(":installed")}
        options = []
        if missing := [m for m in modules if m not in installed]:
            options.append(f"-i {','.join(missing)}")
        if present := [m for m in modules if m in installed]:
            options.append(f"-u {','.join(present)}")
        command = (
            f"timeout -k 5 {APPLY_TIMEOUT} odoo -d {name} --db-filter=^{name}$ {' '.join(options)} "
            '--stop-after-init --no-http --max-cron-threads=0 --workers=0 --db_host="$HOST" --db_user="$USER" '
            '--db_password="$PASSWORD"'
        )
        code, raw = self._exec(name, ["sh", "-c", command])
        if code == 124 or code == 137:
            return outcome(False, "L'installation a pris trop de temps et a été interrompue.", [])
        if code != 0 or workspace.has_fatal_error(raw):
            return outcome(False, "Le module n'a pas pu être installé. Le serveur n'a pas été modifié.",
                           workspace.summarize_output(raw) or [raw.strip()[-400:]])  # fmt: skip
        container = self.docker.containers.get(name)
        container.restart(timeout=10)
        try:
            self._wait_ready(host_for(name, self.settings.labs_domain), timeout=90)
        except LabError:
            tail = container.logs(tail=200).decode(errors="replace")
            return outcome(
                False, "Le module est installé mais Odoo ne redémarre pas.", workspace.summarize_output(tail)
            )
        return outcome(True, "Modifications appliquées : le module est à jour et Odoo a redémarré.",
                       workspace.summarize_output(raw))  # fmt: skip

    def http(self, name: str) -> httpx.Client:
        """Client HTTP du correcteur vers le lab, par le proxy (contrôleurs, assets…). Pas de suivi des redirections."""
        return httpx.Client(
            base_url=self.settings.labs_proxy_url,
            headers={"Host": host_for(name, self.settings.labs_domain)},
            timeout=15,
            follow_redirects=False,
        )

    def client(self, name: str, api_key: str, version: str = "19", login: str = "consultant", lang: str | None = None):
        """Accès du correcteur au lab : JSON-2 en Odoo 19, JSON-RPC en 17 et 18 (même interface).

        `lang` : langue imposée à chaque appel (contexte Odoo) ; sinon, celle de l'utilisateur de la clé.
        """
        host = host_for(name, self.settings.labs_domain)
        if version == "19":
            return OdooClient(self.settings.labs_proxy_url, host, api_key, lang=lang)
        return JsonRpcClient(self.settings.labs_proxy_url, host, name, login, api_key, lang=lang)
