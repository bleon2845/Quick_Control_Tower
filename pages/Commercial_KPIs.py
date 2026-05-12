import streamlit as st
import pandas as pd

from services.api.bigin_deals import deals_to_dataframe


st.set_page_config(
    page_title="Bigin Deals",
    layout="wide"
)


st.title("Bigin CRM - Deals")


# =========================================================
# BOTON CONSULTAR
# =========================================================

if st.button("Consultar Deals"):

    with st.spinner("Consultando Bigin..."):

        try:

            df = deals_to_dataframe()

            st.success(f"Deals obtenidos: {len(df)}")

            st.dataframe(
                df,
                use_container_width=True,
                height=700
            )


            # =========================================================
            # DESCARGAR CSV
            # =========================================================

            csv = df.to_csv(index=False).encode("utf-8")

            st.download_button(
                label="Descargar CSV",
                data=csv,
                file_name="bigin_deals.csv",
                mime="text/csv"
            )


            # =========================================================
            # DESCARGAR EXCEL
            # =========================================================

            excel_file = "bigin_deals.xlsx"

            with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
                df.to_excel(writer, index=False)

            with open(excel_file, "rb") as f:

                st.download_button(
                    label="Descargar Excel",
                    data=f,
                    file_name="bigin_deals.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

        except Exception as e:

            st.error(str(e))