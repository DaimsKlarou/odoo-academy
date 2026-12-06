"""Élection d'un seul processus pour le nettoyage des labs.

L'API tourne avec plusieurs workers (uvicorn --workers 2) : le nettoyage automatique ne doit s'exécuter que dans
l'un d'eux, sinon deux passages simultanés se disputeraient les mêmes labs. Le verrou consultatif PostgreSQL
est lié à la connexion : si le worker élu s'arrête, le verrou est libéré et un autre prend la relève.
"""

import contextlib
import logging

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

logger = logging.getLogger("academy.labs")

LOCK_KEY = 7_302_026  # identifiant arbitraire du verrou, propre au nettoyage des labs


class LeaderLock:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._connection: Connection | None = None

    def acquire(self) -> bool:
        """Vrai si ce processus est (ou devient) le responsable du nettoyage. À appeler avant chaque passage."""
        if self.engine.dialect.name != "postgresql":
            return True  # SQLite (tests, développement léger) : un seul processus
        try:
            if self._connection is not None:
                self._connection.execute(text("SELECT 1"))  # détecte une connexion coupée
                self._connection.commit()
                return True
            connection = self.engine.connect()
            granted = bool(connection.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_KEY}).scalar())
            connection.commit()  # le verrou est lié à la session, pas à la transaction
            if granted:
                self._connection = connection
                logger.info("Nettoyage des labs : ce processus est le responsable")
            else:
                connection.close()
            return granted
        except Exception:
            logger.exception("Verrou du nettoyage des labs indisponible")
            self.release()
            return False

    def release(self) -> None:
        if self._connection is not None:
            with contextlib.suppress(Exception):  # la connexion est peut-être déjà coupée
                self._connection.close()
            self._connection = None
