"""Configuration de l'API, lue depuis les variables d'environnement (préfixe ACADEMY_).

Aucun secret n'a de valeur par défaut : l'API refuse de démarrer sans ACADEMY_SECRET_KEY (règle 19).
"""

from functools import cached_property
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ACADEMY_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "staging", "prod"] = "dev"
    secret_key: str = Field(min_length=32)
    database_url: str = "postgresql+psycopg://academy:academy@localhost:5432/academy"
    allowed_origins: list[str] = ["http://localhost:3000"]

    access_token_minutes: int = 15
    refresh_token_days: int = 30
    # Les cookies "Secure" (et le préfixe __Host-) exigent HTTPS. Désactivable uniquement en développement local.
    cookie_secure: bool = True

    login_max_failures: int = 5
    login_window_minutes: int = 15
    register_max_per_hour: int = 10

    @property
    def is_production(self) -> bool:
        return self.env in ("staging", "prod")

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
