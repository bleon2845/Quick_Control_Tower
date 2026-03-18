import pandas as pd
import streamlit as st

from services import file_service
from utils.ui import (
    apply_global_styles,
    render_sidebar_brand,
    page_header,
    stat_card,
    section_title,
)

st.set_page_config(
    page_title="Status Operation | Quick Control Tower",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()
render_sidebar_brand()

page_header(
    title="Status Operation",
    subtitle="Carga y validación inicial de archivos CSV para análisis operativo."
)

uploaded_file = st.file_uploader(
    "Upload File CSV",
    type=["csv"],
    help="Upload a file CSV to create status operation"
)

if uploaded_file is not None:
    try:
        file_bytes = uploaded_file.read()
        dataframe = file_service.read_csv_with_fallback_encodings(file_bytes)

        validation = file_service.validate_required_columns(dataframe)

        section_title("Required columns validation")

        if not validation["is_valid"]:
            st.error("The file does not contain all required columns.")

            if validation["missing_columns"]:
                st.write("### Missing columns")
                st.write(validation["missing_columns"])

            if validation["extra_columns"]:
                st.write("### Additional columns detected")
                st.write(validation["extra_columns"])

            st.stop()

        st.success("The file contains all required columns.")

        if validation["extra_columns"]:
            st.warning("The file contains additional columns not included in the required structure.")
            st.write("### Additional columns detected")
            st.write(validation["extra_columns"])

        metrics = file_service.compute_basic_metrics(dataframe)

        c1, c2, c3, c4 = st.columns(4)

        with c1:
            stat_card("Rows", f"{metrics['rows']:,}")
        with c2:
            stat_card("Columns", f"{metrics['columns']:,}")
        with c3:
            stat_card("Missing Values", f"{metrics['missing_values']:,}")
        with c4:
            stat_card("Duplicates", f"{metrics['duplicates']:,}")

        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

        section_title("File preview")
        st.dataframe(dataframe.head(50), use_container_width=True)

        section_title("Dataset structure")
        schema_df = file_service.build_schema_dataframe(dataframe)
        st.dataframe(schema_df, use_container_width=True)

        section_title("Quick summary")
        left, right = st.columns([1, 1])

        with left:
            numeric_df = dataframe.select_dtypes(include=["number"])

            if not numeric_df.empty:
                st.markdown(
                    """
                    <div class="qct-panel">
                        <h3 class="qct-panel-title">Numeric statistics</h3>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                st.dataframe(numeric_df.describe().T, use_container_width=True)
            else:
                st.warning("No numeric columns were detected to display statistics.")

        with right:
            st.markdown(
                """
                <div class="qct-panel">
                    <h3 class="qct-panel-title">Initial observations</h3>
                    <p class="qct-text">
                        This module serves as the foundation for operational validations,
                        data quality rules, column standardization, and future PostgreSQL loading.
                    </p>
                    <p class="qct-text">
                        Recommended next steps:
                    </p>
                    <ul class="qct-list">
                        <li>Standard column mapping</li>
                        <li>Data type validation</li>
                        <li>Automated cleaning rules</li>
                        <li>Load to staging database</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True
            )

        csv_download = dataframe.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download processed file",
            data=csv_download,
            file_name="status_operation_processed.csv",
            mime="text/csv"
        )

    except Exception as error:
        st.error(f"Error processing file: {error}")

else:
    st.markdown(
        """
        <div class="qct-empty-state">
            <div class="qct-empty-state-title">No file uploaded</div>
            <div class="qct-empty-state-text">
                Upload a CSV file to start the operational analysis.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )