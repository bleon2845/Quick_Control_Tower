import os

import requests

CLIENT_ID = os.environ["BIGIN_CLIENT_ID"]
CLIENT_SECRET = os.environ["BIGIN_CLIENT_SECRET"]
GRANT_TOKEN = os.environ["BIGIN_OAUTH_CODE"]

url = "https://accounts.zoho.com/oauth/v2/token"

params = {
    "grant_type": "authorization_code",
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "redirect_uri": "http://localhost",
    "code": GRANT_TOKEN,
}

response = requests.post(url, params=params)

print(response.json())
