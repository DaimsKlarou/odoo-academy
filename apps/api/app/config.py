"""Configuration de l'API, lue depuis les variables d'environnement (préfixe ACADEMY_).

Aucun secret n'a de valeur par défaut : l'API refuse de démarrer sans ACADEMY_SECRET_KEY (règle 19).
"""

from functools import cached_property
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ACADEMY_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "staging", "prod"] = "dev"
    secret_key: str = Field(min_length=32)
    database_url: str = "postgresql+psycopg://academy:academy@localhost:5432/academy"
    allowed_origins: list[str] = ["http://localhost:3000", "http://academy.localhost:3000"]

    access_token_minutes: int = 15
    refresh_token_days: int = 30
    # Les cookies "Secure" (et le préfixe __Host-) exigent HTTPS. Désactivable uniquement en développement local.
    cookie_secure: bool = True

    login_max_failures: int = 5
    login_window_minutes: int = 15
    register_max_per_hour: int = 10

    # --- Labs (voir docs/infra/serveurs.md et deploy/labs/) ---
    content_dir: Path = Path(__file__).resolve().parents[3] / "content"
    docker_host: str | None = None  # ex. unix:///Users/<moi>/.colima/default/docker.sock ; sinon DOCKER_HOST
    # Une image privée Odoo Enterprise par version enseignée (images/odoo-lab/README.md).
    labs_images: dict[str, str] = {
        "17": "academy/odoo-lab:17e",
        "18": "academy/odoo-lab:18e",
        "19": "academy/odoo-lab:19e",
    }
    labs_network: str = "academy-labs"
    labs_db_container: str = "academy-labs-db"
    labs_db_admin: str = "labadmin"
    labs_db_password: str | None = None
    labs_proxy_admin_url: str = "http://127.0.0.1:2019"
    # Adresse par laquelle l'API joint les labs (le proxy), et adresse publique donnée à l'apprenant.
    labs_proxy_url: str = "http://127.0.0.1:8090"
    # Les labs partagent le domaine de la plateforme (même « site ») : les cookies d'Odoo fonctionnent dans le
    # cadre du poste de travail. Local : plateforme sur academy.localhost:3100, labs sur *.labs.academy.localhost.
    labs_domain: str = "labs.academy.localhost"
    labs_public_url_template: str = "http://{name}.labs.academy.localhost:8090"
    labs_ttl_minutes: int = 180
    labs_idle_minutes: int = 30
    labs_prepared_minutes: int = 10  # lab préparé mais jamais ouvert : libéré après ce délai
    # Origines autorisées à intégrer l'Odoo des labs dans un cadre (poste de travail Mission).
    labs_frame_ancestors: list[str] = [
        "http://localhost:3000",
        "http://localhost:3100",
        "http://academy.localhost:3000",
        "http://academy.localhost:3100",
    ]
    # E-mails (réinitialisation du mot de passe, rappels). Sans SMTP, les e-mails sont écrits dans le journal.
    public_url: str = "http://academy.localhost:3100"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    mail_from: str = "Kairos Académie <no-reply@academy.localhost>"
    labs_max_active: int = 3  # 8 Go de RAM en local ; à relever sur la VM
    labs_memory: str = "1200m"
    labs_cpus: float = 1.0
    # Capacité et cycle de vie (docs/infra/capacite-labs.md). Les durées sont en minutes.
    labs_infra_memory_mb: int = 900  # PostgreSQL des labs + proxy + marge : à réserver en plus des labs
    labs_hibernate_minutes: int = 10  # sans trafic HTTP : conteneur arrêté, base conservée (reprise ~2 s mesurées)
    labs_start_timeout_minutes: int = 12  # un démarrage plus long est considéré perdu
    labs_orphan_grace_minutes: int = 15  # délai avant de supprimer un conteneur ou une base sans session
    labs_queue_timeout_minutes: int = 15  # attente maximale d'une place
    labs_queue_max: int = 200  # au-delà, la plateforme répond « saturée » au lieu d'allonger la file
    labs_max_parallel_starts: int = 2  # démarrages simultanés (chaque démarrage consomme ~1 CPU pendant ~30 s)
    labs_janitor_seconds: int = 60  # période du nettoyage automatique
    # Instance libre (bac à sable) : arrêtée tant de minutes après être prête, jamais prolongée.
    sandbox_minutes: int = 40

    @property
    def is_production(self) -> bool:
        return self.env in ("staging", "prod")

    @property
    def labs_memory_mb(self) -> int:
        """Mémoire d'un lab en Mo (valeur Docker : « 1200m », « 2g »)."""
        value = self.labs_memory.strip().lower()
        factor = {"k": 1 / 1024, "m": 1, "g": 1024}.get(value[-1])
        return int(float(value[:-1]) * factor) if factor else int(value) // (1024 * 1024)

    @cached_property
    def cookie_prefix(self) -> str:
        # Le préfixe __Host- garantit un cookie limité à l'hôte de l'API, en HTTPS, sur le chemin "/".
        return "__Host-" if self.cookie_secure else ""

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.is_production:
            if not self.cookie_secure:
                raise ValueError("cookie_secure doit être activé en staging et en production")
            if any(origin == "*" or origin.startswith("http://") for origin in self.allowed_origins):
                raise ValueError("allowed_origins doit lister des origines HTTPS explicites en production")
        return self
