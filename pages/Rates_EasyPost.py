import io
import requests
import pandas as pd
import streamlit as st

from pathlib import Path
from datetime import datetime


# =========================
# CONFIG
# =========================

EASYPOST_API_KEY = st.secrets["EASYPOST_API_KEY"]
EASYPOST_URL = "https://api.easypost.com/v2/shipments"
DOWNLOADS_PATH = Path.home() / "Downloads"


TO_FIELDS = [
    "name", "street1", "street2", "city", "state", "zip", "country", "phone", "email"
]

FROM_FIELDS = [
    "name", "street1", "street2", "city", "state", "zip", "country", "phone", "email"
]

PARCEL_FIELDS = [
    "length", "width", "height", "weight"
]


# =========================
# HELPERS
# =========================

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


def build_address(row, start_index, fields):
    address = {}

    for position, field in enumerate(fields):
        value = clean_value(row.iloc[start_index + position])

        if value is not None:
            address[field] = value

    return address


def build_parcel(row):
    parcel = {}

    start_index = 18  # Columna S

    for position, field in enumerate(PARCEL_FIELDS):
        value = clean_number(row.iloc[start_index + position])

        if value is not None:
            parcel[field] = value

    return parcel


def get_rates_from_easypost(to_address, from_address, parcel):
    payload = {
        "shipment": {
            "to_address": to_address,
            "from_address": from_address,
            "parcel": parcel
        }
    }

    response = requests.post(
        EASYPOST_URL,
        auth=(EASYPOST_API_KEY, ""),
        json=payload,
        timeout=60
    )

    if response.status_code not in [200, 201]:
        raise Exception(response.text)

    return response.json()


def save_partial_results(results, batch_number):
    df_partial = pd.DataFrame(results)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = DOWNLOADS_PATH / f"easypost_rates_batch_{batch_number}_{timestamp}.xlsx"

    df_partial.to_excel(file_path, index=False)

    return file_path


def dataframe_to_excel(df):
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Rates")

    output.seek(0)
    return output


# =========================
# MAIN PROCESS
# =========================

def process_excel(file):
    df = pd.read_excel(file)

    results = []
    batch_results = []
    batch_number = 1

    total_rows = len(df)

    progress_bar = st.progress(0)
    status_text = st.empty()
    saved_files_container = st.container()

    for index, row in df.iterrows():
        service_reference = clean_value(row.iloc[0])  # Primera columna: name

        try:
            to_address = build_address(row, 0, TO_FIELDS)       # A:I
            from_address = build_address(row, 9, FROM_FIELDS)   # J:R
            parcel = build_parcel(row)                          # S:V

            shipment = get_rates_from_easypost(
                to_address=to_address,
                from_address=from_address,
                parcel=parcel
            )

            rates = shipment.get("rates", [])

            if not rates:
                record = {
                    "service_reference": service_reference,
                    "row_excel": index + 2,
                    "shipment_id": shipment.get("id"),
                    "status": "NO_RATES",
                    "message": str(shipment.get("messages")),
                    "carrier": None,
                    "service": None,
                    "rate": None,
                    "currency": None,
                    "delivery_days": None,
                    "delivery_date": None,
                    "to_zip": to_address.get("zip"),
                    "to_country": to_address.get("country"),
                    "from_zip": from_address.get("zip"),
                    "from_country": from_address.get("country"),
                    "length": parcel.get("length"),
                    "width": parcel.get("width"),
                    "height": parcel.get("height"),
                    "weight": parcel.get("weight"),
                }

                results.append(record)
                batch_results.append(record)

            else:
                for rate in rates:
                    record = {
                        "service_reference": service_reference,
                        "row_excel": index + 2,
                        "shipment_id": shipment.get("id"),
                        "status": "OK",
                        "message": None,
                        "carrier": rate.get("carrier"),
                        "service": rate.get("service"),
                        "rate": rate.get("rate"),
                        "currency": rate.get("currency"),
                        "delivery_days": rate.get("delivery_days"),
                        "delivery_date": rate.get("delivery_date"),
                        "to_zip": to_address.get("zip"),
                        "to_country": to_address.get("country"),
                        "from_zip": from_address.get("zip"),
                        "from_country": from_address.get("country"),
                        "length": parcel.get("length"),
                        "width": parcel.get("width"),
                        "height": parcel.get("height"),
                        "weight": parcel.get("weight"),
                    }

                    results.append(record)
                    batch_results.append(record)

        except Exception as error:
            record = {
                "service_reference": service_reference,
                "row_excel": index + 2,
                "shipment_id": None,
                "status": "ERROR",
                "message": str(error),
                "carrier": None,
                "service": None,
                "rate": None,
                "currency": None,
                "delivery_days": None,
                "delivery_date": None,
            }

            results.append(record)
            batch_results.append(record)

        if (index + 1) % 100 == 0:
            saved_path = save_partial_results(batch_results, batch_number)

            with saved_files_container:
                st.info(f"Archivo parcial guardado: {saved_path}")

            batch_results = []
            batch_number += 1

        progress_bar.progress((index + 1) / total_rows)
        status_text.text(f"Procesando cotización {index + 1} de {total_rows}")

    if batch_results:
        saved_path = save_partial_results(batch_results, batch_number)

        with saved_files_container:
            st.info(f"Archivo parcial final guardado: {saved_path}")

    final_df = pd.DataFrame(results)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    final_path = DOWNLOADS_PATH / f"easypost_rates_full_{timestamp}.xlsx"
    final_df.to_excel(final_path, index=False)

    st.success(f"Archivo consolidado guardado en: {final_path}")

    return final_df


# =========================
# STREAMLIT PAGE
# =========================

st.set_page_config(
    page_title="Quotes EasyPost",
    layout="wide"
)

st.title("Quotes EasyPost")
st.caption("Cotización masiva de tarifas usando EasyPost API")

st.info(
    """
    Estructura esperada del Excel:
    - Columnas A:I: datos del destinatario / TO
    - Columnas J:R: datos del origen / FROM
    - Columnas S:V: medidas y peso del paquete
    - La primera columna `name` se usará como `service_reference`
    """
)

uploaded_file = st.file_uploader(
    "Carga el archivo Excel para cotizar",
    type=["xlsx"]
)

if uploaded_file:
    preview_df = pd.read_excel(uploaded_file)

    st.subheader("Vista previa del archivo")
    st.dataframe(preview_df.head(20), use_container_width=True)

    st.write(f"Total de filas detectadas: **{len(preview_df)}**")

    if st.button("Ejecutar cotización", type="primary"):
        uploaded_file.seek(0)

        with st.spinner("Consultando tarifas en EasyPost..."):
            rates_df = process_excel(uploaded_file)

        st.subheader("Resultado de tarifas")
        st.dataframe(rates_df, use_container_width=True)

        excel_file = dataframe_to_excel(rates_df)

        st.download_button(
            label="Descargar resultado consolidado",
            data=excel_file,
            file_name="easypost_rates_result.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )