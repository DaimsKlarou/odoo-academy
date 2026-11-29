"""Chiffrement des secrets de session (identifiants du consultant, clés API du lab)."""

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken


def _fernet(secret_key: str) -> Fernet:
    # Clé dérivée et dédiée : un secret différent de celui qui signe les jetons de session.
    derived = hashlib.sha256(b"academy-lab-secrets:" + secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt(secret_key: str, data: dict) -> str:
    return _fernet(secret_key).encrypt(json.dumps(data).encode()).decode()


def decrypt(secret_key: str, token: str | None) -> dict:
    if not token:
        return {}
    try:
        return json.loads(_fernet(secret_key).decrypt(token.encode()))
    except InvalidToken:
        return {}
