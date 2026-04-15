import requests
from typing import Any, Dict, Optional


class BaseApiService:
    def __init__(self, base_url: str, api_key: str, timeout: int = 90) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {
            "ms-apikey": api_key,
            "Content-Type": "application/json",
        }

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:
            response = requests.get(
                url=url,
                headers=self.headers,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.ReadTimeout as error:
            raise TimeoutError(f"Timeout calling {url} with params {params}") from error
        except requests.exceptions.RequestException as error:
            raise ConnectionError(f"Error calling {url} with params {params}: {error}") from error

        try:
            return response.json()
        except Exception as error:
            raise ValueError(f"Invalid JSON response from {url}: {error}") from error