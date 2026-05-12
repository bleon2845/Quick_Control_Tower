import requests

from services.bigin_config import (
    BIGIN_CLIENT_ID,
    BIGIN_CLIENT_SECRET,
    BIGIN_REFRESH_TOKEN
)


def get_bigin_access_token():

    url = "https://accounts.zoho.com/oauth/v2/token"

    params = {
        "refresh_token": BIGIN_REFRESH_TOKEN,
        "client_id": BIGIN_CLIENT_ID,
        "client_secret": BIGIN_CLIENT_SECRET,
        "grant_type": "refresh_token"
    }

    response = requests.post(
        url,
        params=params
    )

    data = response.json()

    print("OAuth response:")
    print(data)

    if "access_token" not in data:
        raise Exception(f"Error OAuth Bigin: {data}")

    return data["access_token"]


if __name__ == "__main__":

    token = get_bigin_access_token()

    print("\nACCESS TOKEN:")
    print(token)