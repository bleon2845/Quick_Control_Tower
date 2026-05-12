import requests
import pandas as pd

from services.api.bigin_auth import get_bigin_access_token

from services.bigin_config import BIGIN_BASE_URL


def get_pipeline_fields():

    access_token = get_bigin_access_token()

    url = f"{BIGIN_BASE_URL}/settings/fields"

    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}"
    }

    params = {
        "module": "Pipelines"
    }

    response = requests.get(
        url,
        headers=headers,
        params=params
    )

    data = response.json()

    print("\nRESPONSE:\n")
    print(data)

    return data


def fields_to_dataframe():

    data = get_pipeline_fields()

    rows = []

    for field in data.get("fields", []):

        rows.append({

            "display_label": field.get("display_label"),

            "api_name": field.get("api_name"),

            "data_type": field.get("data_type"),

            "field_label": field.get("field_label"),

            "required": field.get("required"),

            "read_only": field.get("read_only"),

            "custom_field": field.get("custom_field")
        })

    df = pd.DataFrame(rows)

    return df


if __name__ == "__main__":

    print("\nCONSULTANDO CAMPOS DE PIPELINES...\n")

    df = fields_to_dataframe()

    print(df)