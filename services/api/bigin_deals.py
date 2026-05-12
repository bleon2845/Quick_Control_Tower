import requests
import pandas as pd

from services.api.bigin_auth import get_bigin_access_token
from services.bigin_config import BIGIN_BASE_URL


# =========================================================
# OBTENER TODOS LOS CAMPOS DISPONIBLES
# =========================================================

def get_all_fields():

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

    if "fields" not in data:
        raise Exception(f"Error obteniendo fields: {data}")

    fields = data["fields"]

    api_names = []

    for field in fields:

        api_name = field.get("api_name")

        if api_name:
            api_names.append(api_name)

    return api_names


# =========================================================
# OBTENER DEALS
# =========================================================

def get_bigin_deals(page=1, per_page=200):

    print("\nCONSULTANDO DEALS...\n")

    access_token = get_bigin_access_token()

    # TRAER TODOS LOS CAMPOS
    fields = get_all_fields()

    print("\nTOTAL CAMPOS:")
    print(len(fields))

    print("\nLISTA CAMPOS:")
    print(fields)

    url = f"{BIGIN_BASE_URL}/Pipelines"

    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}"
    }

    params = {
        "fields": ",".join(fields),
        "page": page,
        "per_page": per_page
    }

    response = requests.get(
        url,
        headers=headers,
        params=params
    )

    data = response.json()

    print("\nRESPONSE BIGIN:\n")
    print(data)

    if "data" not in data:
        raise Exception(f"Error obteniendo deals: {data}")

    return data["data"]


# =========================================================
# CONVERTIR A DATAFRAME
# =========================================================

def deals_to_dataframe():

    deals = get_bigin_deals()

    if not deals:
        return pd.DataFrame()

    rows = []

    for deal in deals:

        clean_row = {}

        for key, value in deal.items():

            # Convertir diccionarios a texto
            if isinstance(value, dict):

                if "name" in value:
                    clean_row[key] = value.get("name")
                else:
                    clean_row[key] = str(value)

            # Convertir listas a texto
            elif isinstance(value, list):

                clean_row[key] = str(value)

            else:
                clean_row[key] = value

        rows.append(clean_row)

    df = pd.DataFrame(rows)

    return df


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    df = deals_to_dataframe()

    print("\nDATAFRAME:\n")

    print(df.head())

    print("\nCOLUMNAS:\n")

    print(df.columns.tolist())

    print("\nTOTAL REGISTROS:")
    print(len(df))