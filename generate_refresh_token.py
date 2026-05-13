import os

import requests

CLIENT_ID = os.environ["BIGIN_CLIENT_ID"].strip()
CLIENT_SECRET = os.environ["BIGIN_CLIENT_SECRET"].strip()
GRANT_TOKEN = os.environ["BIGIN_OAUTH_CODE"].strip()

accounts_base = os.environ.get("ZOHO_ACCOUNTS_BASE", "https://accounts.zoho.com").rstrip("/")
url = f"{accounts_base}/oauth/v2/token"

form = {
    "grant_type": "authorization_code",
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "redirect_uri": "http://localhost",
    "code": GRANT_TOKEN,
}

response = requests.post(
    url,
    data=form,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    timeout=60,
)

print("HTTP", response.status_code)
try:
    body = response.json()
except Exception:
    print(response.text)
    raise SystemExit(1)

print(body)
if "error" in body:
    raise SystemExit(1)