"""Cliente mínimo de Microsoft Graph con credenciales de aplicación (client credentials).

Usa ``requests`` sin SDK, según docs/modules/Automations.md.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Iterator
from urllib.parse import quote

import requests

from services.secrets_env import get_config_value

GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
TOKEN_URL_TEMPLATE = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

_TIMEOUT_SECONDS = 30
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = 1.0
# Renueva el token un poco antes de que venza.
_TOKEN_EXPIRY_MARGIN_SECONDS = 120
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class GraphAuthError(RuntimeError):
    """Falta configuración o Microsoft rechazó las credenciales o permisos."""


@dataclass(frozen=True)
class GraphConfig:
    tenant_id: str
    client_id: str
    client_secret: str
    mailbox: str | None = None

    @classmethod
    def from_env(cls) -> GraphConfig:
        values = {
            "MS_GRAPH_TENANT_ID": get_config_value("MS_GRAPH_TENANT_ID"),
            "MS_GRAPH_CLIENT_ID": get_config_value("MS_GRAPH_CLIENT_ID"),
            "MS_GRAPH_CLIENT_SECRET": get_config_value("MS_GRAPH_CLIENT_SECRET"),
        }
        missing = [key for key, value in values.items() if not value]
        if missing:
            raise GraphAuthError(f"Faltan variables en .env: {', '.join(missing)}")
        return cls(
            tenant_id=values["MS_GRAPH_TENANT_ID"] or "",
            client_id=values["MS_GRAPH_CLIENT_ID"] or "",
            client_secret=values["MS_GRAPH_CLIENT_SECRET"] or "",
            mailbox=get_config_value("MS_GRAPH_MAILBOX"),
        )


class GraphMailClient:
    def __init__(
        self,
        config: GraphConfig | None = None,
        *,
        session: requests.Session | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config or GraphConfig.from_env()
        self._http = session or requests.Session()
        self._clock = clock
        self._sleep = sleep
        self._token: str | None = None
        self._token_expires_at = 0.0

    @property
    def mailbox(self) -> str | None:
        return self._config.mailbox

    def get_access_token(self) -> str:
        if self._token and self._clock() < self._token_expires_at:
            return self._token
        url = TOKEN_URL_TEMPLATE.format(tenant_id=self._config.tenant_id)
        response = self._send(
            "POST",
            url,
            data={
                "client_id": self._config.client_id,
                "client_secret": self._config.client_secret,
                "scope": GRAPH_SCOPE,
                "grant_type": "client_credentials",
            },
        )
        payload = _json(response)
        if response.status_code != 200 or "access_token" not in payload:
            raise GraphAuthError(
                f"Microsoft rechazó las credenciales: {_error_text(payload, response)}"
            )
        expires_in = int(payload.get("expires_in", 3600))
        self._token = str(payload["access_token"])
        self._token_expires_at = self._clock() + max(0, expires_in - _TOKEN_EXPIRY_MARGIN_SECONDS)
        return self._token

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET a Graph (``path`` relativo a /v1.0 o URL ``@odata.nextLink``). Devuelve el JSON."""
        return _json(self._get_checked(path, params))

    def get_bytes(self, path: str) -> bytes:
        """GET a Graph que devuelve contenido binario (por ejemplo ``.../$value``)."""
        return self._get_checked(path, None).content

    def download_attachment(
        self, message_id: str, attachment_id: str, *, mailbox: str | None = None
    ) -> bytes:
        target = mailbox or self._config.mailbox
        if not target:
            raise GraphAuthError("Falta MS_GRAPH_MAILBOX en .env")
        return self.get_bytes(
            f"users/{quote(target)}/messages/{quote(message_id, safe='')}"
            f"/attachments/{quote(attachment_id, safe='')}/$value"
        )

    def _get_checked(self, path: str, params: dict[str, Any] | None) -> requests.Response:
        if path.startswith(GRAPH_BASE_URL + "/"):
            url = path
        elif path.startswith("http"):
            raise ValueError("Solo se permiten URLs de Microsoft Graph")
        else:
            url = f"{GRAPH_BASE_URL}/{path.lstrip('/')}"
        response = self._send(
            "GET",
            url,
            params=params,
            headers={"Authorization": f"Bearer {self.get_access_token()}"},
        )
        if response.status_code in (401, 403):
            payload = _json(response)
            raise GraphAuthError(f"Sin permiso en Graph: {_error_text(payload, response)}")
        if response.status_code >= 400:
            payload = _json(response)
            raise ConnectionError(
                f"Graph respondió {response.status_code}: {_error_text(payload, response)}"
            )
        return response

    def iter_items(
        self, path: str, params: dict[str, Any] | None = None, *, max_items: int | None = None
    ) -> Iterator[dict[str, Any]]:
        """Recorre una colección de Graph siguiendo ``@odata.nextLink``."""
        count = 0
        page: dict[str, Any] | None = self.get(path, params)
        while page is not None:
            for item in page.get("value", []):
                if max_items is not None and count >= max_items:
                    return
                count += 1
                yield item
            next_link = page.get("@odata.nextLink")
            page = self.get(str(next_link)) if next_link else None

    def get_inbox_summary(self, mailbox: str | None = None) -> dict[str, Any]:
        """Nombre y conteo de la bandeja de entrada. Sirve para probar Mail.Read."""
        target = mailbox or self._config.mailbox
        if not target:
            raise GraphAuthError("Falta MS_GRAPH_MAILBOX en .env")
        return self.get(
            f"users/{target}/mailFolders/inbox",
            params={"$select": "displayName,totalItemCount,unreadItemCount"},
        )

    def _send(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                response = self._http.request(method, url, timeout=_TIMEOUT_SECONDS, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as error:
                if attempt >= _MAX_ATTEMPTS:
                    raise ConnectionError(f"No se pudo conectar con Microsoft: {error}") from error
                self._sleep(_BACKOFF_SECONDS * attempt)
                continue
            if response.status_code in _RETRYABLE_STATUS and attempt < _MAX_ATTEMPTS:
                retry_after = response.headers.get("Retry-After", "")
                wait = float(retry_after) if retry_after.isdigit() else _BACKOFF_SECONDS * attempt
                self._sleep(wait)
                continue
            return response
        raise ConnectionError("No se pudo conectar con Microsoft")  # pragma: no cover


def _json(response: requests.Response) -> dict[str, Any]:
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _error_text(payload: dict[str, Any], response: requests.Response) -> str:
    # Token endpoint: error/error_description. Graph: error.code/error.message.
    error = payload.get("error")
    if isinstance(error, dict):
        return f"{error.get('code', '')} {error.get('message', '')}".strip()
    if error:
        description = str(payload.get("error_description", "")).split("\r\n")[0]
        return f"{error} {description}".strip()
    return f"HTTP {response.status_code}"
