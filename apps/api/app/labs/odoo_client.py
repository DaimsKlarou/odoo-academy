"""Client minimal de l'API JSON-2 d'Odoo 19 (POST /json/2/<modèle>/<méthode>, clé API en bearer).

Format vérifié dans odoo/addons/rpc/controllers/json2.py : les arguments nommés vont dans le corps JSON,
les enregistrements visés dans "ids", le contexte dans "context".
"""

from typing import Any

import httpx


def with_lang(kwargs: dict[str, Any], lang: str | None) -> dict[str, Any]:
    """Ajoute la langue au contexte de l'appel, sans écraser une langue choisie par l'appelant ni son dictionnaire."""
    if lang is None:
        return kwargs
    return {**kwargs, "context": {"lang": lang, **(kwargs.get("context") or {})}}


class OdooError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"{status} {message}")
        self.status = status
        self.message = message


class OdooClient:
    def __init__(self, base_url: str, host: str, api_key: str, timeout: float = 30.0, lang: str | None = None) -> None:
        self._lang = lang  # langue imposée à chaque appel ; sinon celle de l'utilisateur de la clé
        # Le proxy aiguille vers le bon lab d'après l'en-tête Host.
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Host": host, "Authorization": f"bearer {api_key}"},
            timeout=timeout,
        )

    def call(self, model: str, method: str, ids: list[int] | None = None, **kwargs: Any) -> Any:
        body = with_lang(kwargs, self._lang)
        if ids:
            body["ids"] = ids
        response = self._http.post(f"/json/2/{model}/{method}", json=body)
        if response.status_code >= 400:
            try:
                message = response.json().get("message", response.text)
            except ValueError:
                message = response.text
            raise OdooError(response.status_code, str(message)[:300])
        return response.json()

    def search_read(self, model: str, domain: list, fields: list[str], **kwargs: Any) -> list[dict]:
        return self.call(model, "search_read", domain=domain, fields=fields, **kwargs)

    def search_count(self, model: str, domain: list, **kwargs: Any) -> int:
        return self.call(model, "search_count", domain=domain, **kwargs)

    def close(self) -> None:
        self._http.close()


class JsonRpcClient:
    """Client JSON-RPC pour Odoo 17 et 18 (l'API JSON-2 n'existe qu'à partir d'Odoo 19).

    Même interface que OdooClient : les correcteurs (check.py) sont identiques d'une version à l'autre.
    La clé API sert de mot de passe (execute_kw), comme le permet Odoo depuis la version 14.
    """

    def __init__(
        self,
        base_url: str,
        host: str,
        database: str,
        login: str,
        api_key: str,
        timeout: float = 30.0,
        lang: str | None = None,
    ):
        self._lang = lang
        self._http = httpx.Client(base_url=base_url, headers={"Host": host}, timeout=timeout)
        self._database = database
        self._api_key = api_key
        self._uid = self._rpc("common", "authenticate", [database, login, api_key, {}])
        if not self._uid:
            raise OdooError(401, "Clé API refusée par le lab")

    def _rpc(self, service: str, method: str, args: list) -> Any:
        payload = {"jsonrpc": "2.0", "method": "call", "params": {"service": service, "method": method, "args": args}}
        response = self._http.post("/jsonrpc", json=payload)
        if response.status_code >= 400:
            raise OdooError(response.status_code, response.text[:300])
        body = response.json()
        if "error" in body:
            data = body["error"].get("data") or {}
            raise OdooError(500, str(data.get("message") or body["error"].get("message"))[:300])
        return body.get("result")

    def call(self, model: str, method: str, ids: list[int] | None = None, **kwargs: Any) -> Any:
        kwargs = with_lang(kwargs, self._lang)
        args = [ids] if ids else []
        if method == "create" and "vals_list" in kwargs:
            # En JSON-RPC (17, 18), Odoo attend les valeurs de create en argument positionnel.
            args = [kwargs.pop("vals_list")]
        elif method == "write" and "vals" in kwargs:
            # Le nom du paramètre de write varie selon les modèles (vals, values) : positionnel aussi.
            args = [ids, kwargs.pop("vals")]
        return self._rpc(
            "object", "execute_kw", [self._database, self._uid, self._api_key, model, method, args, kwargs]
        )

    def search_read(self, model: str, domain: list, fields: list[str], **kwargs: Any) -> list[dict]:
        return self.call(model, "search_read", domain=domain, fields=fields, **kwargs)

    def search_count(self, model: str, domain: list, **kwargs: Any) -> int:
        return self.call(model, "search_count", domain=domain, **kwargs)

    def close(self) -> None:
        self._http.close()
