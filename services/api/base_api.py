import requests


class BaseApiService:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {
            "ms-apikey": api_key,
            "Content-Type": "application/json"
        }

    def get(self, endpoint: str, params: dict = None):
        url = f"{self.base_url}{endpoint}"

        try:
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30
            )

            try:
                body = response.json()
            except Exception:
                body = response.text

            return {
                "status_code": response.status_code,
                "ok": response.ok,
                "data": body
            }

        except Exception as e:
            return {
                "ok": False,
                "error": str(e)
            }