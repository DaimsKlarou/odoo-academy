"""Client minimal de l'API JSON-2 d'Odoo 19 (POST /json/2/<modèle>/<méthode>, clé API en bearer).

Format vérifié dans odoo/addons/rpc/controllers/json2.py : les arguments nommés vont dans le corps JSON,
les enregistrements visés dans "ids", le contexte dans "context".
"""

from typing import Any

import httpx


class OdooError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"{status} {message}")
        self.status = status
        self.message = message


class OdooClient:
    def __init__(self, base_url: str, host: str, api_key: str, timeout: float = 30.0) -> None:
        # Le proxy aiguille vers le bon lab d'après l'en-tête Host.
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Host": host, "Authorization": f"bearer {api_key}"},
            timeout=timeout,
        )

    def call(self, model: str, method: str, ids: list[int] | None = None, **kwargs: Any) -> Any:
        body = {**kwargs}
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
