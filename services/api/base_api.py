import requests
from typing import Any, Dict, Optional


class BaseApiService:
    def __init__(self, base_url: str, api_key: str, timeout: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {
            "ms-apikey": api_key,
            "Content-Type": "application/json",
        }

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        response = requests.get(
            url=url,
            headers=self.headers,
            params=params,
            timeout=self.timeout,
        )
        response.raise_for_status()

        try:
            return response.json()
        except Exception as error:
            raise ValueError(f"La respuesta no es un JSON válido: {error}") from error