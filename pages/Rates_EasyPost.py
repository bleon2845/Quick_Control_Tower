import io
import requests
import pandas as pd
import streamlit as st

from pathlib import Path
from datetime import datetime


# =========================================================
# CONFIG
# =========================================================

EASYPOST_API_KEY = st.secrets["EASYPOST_API_KEY"]

EASYPOST_URL = "https://api.easypost.com/v2/shipments"

CARRIER_ACCOUNTS_URL = "https://api.easypost.com/v2/carrier_accounts"

DOWNLOADS_PATH = Path.home() / "Downloads"

FEDEX_CARRIER_ID = "ca_86ff67209e564e4abad277722842ce3f"


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="Quotes EasyPost",
    layout="wide"
)

st.title("Quotes EasyPost")

st.caption(
    "Cotización masiva usando EasyPost API"
)


# =========================================================
# HELPERS
# =========================================================

def clean_value(value):

    if pd.isna(value):
        return None

    value = str(value).strip()

    if value == "":
        return None

    return value


def clean_number(value):

    if pd.isna(value):
        return None

    value = str(value).strip().replace(",", ".")

    if value == "":
        return None

    return float(value)


# =========================================================
# BUILD TO ADDRESS
# =========================================================

def build_to_address(row):

    return {
        "name": clean_value(row["NAME"]),
        "street1": clean_value(row["STREET1"]),
        "street2": clean_value(row["STREET2"]),
        "city": clean_value(row["CITY"]),
        "state": clean_value(row["STATE"]),
        "zip": clean_value(row["ZIP"]),
        "country": clean_value(row["COUNTRY"]),
        "phone": clean_value(row["PHONE"]),
        "email": clean_value(row["EMAIL"]),
        "residential": True
    }


# =========================================================
# BUILD FROM ADDRESS
# =========================================================

def build_from_address(row):

    return {
        "name": clean_value(row["NAME.1"]),
        "street1": clean_value(row["STREET1.1"]),
        "street2": clean_value(row["STREET2.1"]),
        "city": clean_value(row["CITY.1"]),
        "state": clean_value(row["STATE.1"]),
        "zip": clean_value(row["ZIP.1"]),
        "country": clean_value(row["COUNTRY.1"]),
        "phone": clean_value(row["PHONE.1"]),
        "email": clean_value(row["EMAIL.1"]),
        "residential": False
    }


# =========================================================
# BUILD PARCEL
# =========================================================
# EASYPOST:
# - dimensions -> inches
# - weight -> ounces
#
# El Excel viene:
# - dimensiones en pulgadas
# - peso en libras
#
# Se convierte:
# lb -> oz
# =========================================================

def build_parcel(row):

    weight_lb = clean_number(row["WEIGHT"])

    weight_oz = None

    if weight_lb is not None:

        weight_oz = weight_lb * 16

    return {
        "length": clean_number(row["LENGHT"]),
        "width": clean_number(row["WIDTH"]),
        "height": clean_number(row["HEIGHT"]),
        "weight": weight_oz
    }


# =========================================================
# VALIDATE FEDEX ACCOUNT
# =========================================================

def validate_fedex_account():

    response = requests.get(
        CARRIER_ACCOUNTS_URL,
        auth=(EASYPOST_API_KEY, ""),
        timeout=60
    )

    if response.status_code != 200:

        raise Exception(
            f"""
            Error consultando carrier accounts:

            {response.text}
            """
        )

    accounts = response.json()

    for account in accounts:

        if account.get("id") == FEDEX_CARRIER_ID:

            return {
                "status": "FOUND",
                "account": account
            }

    return {
        "status": "NOT_FOUND",
        "account": None
    }


# =========================================================
# GET RATES
# =========================================================

def get_rates_from_easypost(
    to_address,
    from_address,
    parcel,
    selected_carrier
):

    shipment_data = {
        "to_address": to_address,
        "from_address": from_address,
        "parcel": parcel
    }

    # =====================================================
    # SOLO FEDEX
    # =====================================================

    if selected_carrier == "FedEx":

        shipment_data["carrier_accounts"] = [
            FEDEX_CARRIER_ID
        ]

    payload = {
        "shipment": shipment_data
    }

    # DEBUG PAYLOAD
    print("=" * 80)
    print("PAYLOAD:")
    print(payload)

    response = requests.post(
        EASYPOST_URL,
        auth=(EASYPOST_API_KEY, ""),
        json=payload,
        timeout=60
    )

    # DEBUG RESPONSE
    print("STATUS CODE:")
    print(response.status_code)

    print("RESPONSE:")
    print(response.text)

    if response.status_code not in [200, 201]:

        raise Exception(
            f"""
            STATUS: {response.status_code}

            RESPONSE:
            {response.text}
            """
        )

    return response.json()


# =========================================================
# SAVE PARTIAL RESULTS
# =========================================================

def save_partial_results(
    results,
    batch_number
):

    df_partial = pd.DataFrame(results)

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    file_path = (
        DOWNLOADS_PATH
        / f"easypost_rates_batch_{batch_number}_{timestamp}.xlsx"
    )

    df_partial.to_excel(
        file_path,
        index=False
    )

    return file_path


# =========================================================
# EXPORT FINAL EXCEL
# =========================================================

def dataframe_to_excel(df):

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Rates"
        )

    output.seek(0)

    return output


# =========================================================
# PROCESS EXCEL
# =========================================================

def process_excel(
    file,
    selected_carrier
):

    df = pd.read_excel(file)

    results = []

    batch_results = []

    batch_number = 1

    total_rows = len(df)

    progress_bar = st.progress(0)

    status_text = st.empty()

    logs_container = st.container()

    for index, row in df.iterrows():

        service_reference = clean_value(
            row["NAME"]
        )

        try:

            to_address = build_to_address(row)

            from_address = build_from_address(row)

            parcel = build_parcel(row)

            shipment = get_rates_from_easypost(
                to_address=to_address,
                from_address=from_address,
                parcel=parcel,
                selected_carrier=selected_carrier
            )

            rates = shipment.get("rates", [])

            messages = shipment.get(
                "messages",
                []
            )

            # =================================================
            # DEBUG
            # =================================================

            print("=" * 80)
            print("SHIPMENT ID:")
            print(shipment.get("id"))

            print("MESSAGES:")
            print(messages)

            # =================================================
            # NO RATES
            # =================================================

            if not rates:

                record = {
                    "service_reference": service_reference,
                    "status": "NO_RATES",
                    "message": str(messages),
                    "carrier": None,
                    "service": None,
                    "rate": None,
                    "currency": None,
                    "delivery_days": None,
                    "delivery_date": None,
                    "weight_oz_sent": parcel.get("weight")
                }

                results.append(record)

                batch_results.append(record)

            # =================================================
            # RATES
            # =================================================

            else:

                for rate in rates:

                    record = {
                        "service_reference": service_reference,
                        "carrier": rate.get("carrier"),
                        "service": rate.get("service"),
                        "rate": rate.get("rate"),
                        "currency": rate.get("currency"),
                        "delivery_days": rate.get("delivery_days"),
                        "delivery_date": rate.get("delivery_date"),
                        "billing_type": rate.get("billing_type"),
                        "carrier_account_id": rate.get("carrier_account_id"),
                        "shipment_id": shipment.get("id"),
                        "weight_oz_sent": parcel.get("weight"),
                        "status": "OK"
                    }

                    results.append(record)

                    batch_results.append(record)

        except Exception as error:

            record = {
                "service_reference": service_reference,
                "status": "ERROR",
                "message": str(error),
                "carrier": None,
                "service": None,
                "rate": None
            }

            results.append(record)

            batch_results.append(record)

        # =====================================================
        # SAVE EACH 100
        # =====================================================

        if (index + 1) % 100 == 0:

            saved_path = save_partial_results(
                batch_results,
                batch_number
            )

            with logs_container:

                st.success(
                    f"""
                    Archivo parcial guardado:

                    {saved_path}
                    """
                )

            batch_results = []

            batch_number += 1

        # =====================================================
        # PROGRESS
        # =====================================================

        progress_bar.progress(
            (index + 1) / total_rows
        )

        status_text.text(
            f"""
            Procesando:
            {index + 1} de {total_rows}
            """
        )

    # =========================================================
    # SAVE LAST BATCH
    # =========================================================

    if batch_results:

        saved_path = save_partial_results(
            batch_results,
            batch_number
        )

        st.success(
            f"""
            Último archivo parcial guardado:

            {saved_path}
            """
        )

    final_df = pd.DataFrame(results)

    return final_df


# =========================================================
# VALIDATE FEDEX BUTTON
# =========================================================

st.subheader("Validación Carrier Account")

if st.button("Validar Carrier FedEx"):

    with st.spinner("Validando carrier account..."):

        validation = validate_fedex_account()

    if validation["status"] == "FOUND":

        st.success(
            "Carrier account FedEx encontrado correctamente"
        )

        st.json(validation["account"])

    else:

        st.error(
            "Carrier account FedEx NO encontrado"
        )


# =========================================================
# SELECT CARRIER
# =========================================================

selected_carrier = st.selectbox(
    "Selecciona transportadora",
    [
        "Todos",
        "FedEx"
    ]
)


# =========================================================
# FILE UPLOAD
# =========================================================

uploaded_file = st.file_uploader(
    "Carga archivo Excel",
    type=["xlsx"]
)

if uploaded_file:

    preview_df = pd.read_excel(
        uploaded_file
    )

    st.subheader("Columnas detectadas")

    st.write(
        preview_df.columns.tolist()
    )

    st.subheader("Vista previa")

    st.dataframe(
        preview_df.head(10),
        use_container_width=True
    )

    st.write(
        f"""
        Total registros:
        {len(preview_df)}
        """
    )

    # =====================================================
    # EXECUTE
    # =====================================================

    if st.button(
        "Ejecutar cotización",
        type="primary"
    ):

        uploaded_file.seek(0)

        with st.spinner(
            "Consultando tarifas EasyPost..."
        ):

            rates_df = process_excel(
                uploaded_file,
                selected_carrier
            )

        st.subheader("Resultado")

        st.dataframe(
            rates_df,
            use_container_width=True
        )

        # =================================================
        # DOWNLOAD
        # =================================================

        excel_file = dataframe_to_excel(
            rates_df
        )

        st.download_button(
            label="Descargar resultado",
            data=excel_file,
            file_name="easypost_rates_result.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )