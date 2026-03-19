import pandas as pd
import streamlit as st

from services import file_service, data_transform, data_analysis, charts_service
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
    subtitle="Carga, validación y resumen operativo de órdenes."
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

        dataframe = data_transform.add_planning_column(dataframe)
        daily_status_df = data_analysis.get_daily_status_dataframe(dataframe)

        metrics = file_service.compute_basic_metrics(daily_status_df)
        planning_kpis = data_analysis.build_planning_kpis(daily_status_df)

        c1, c2, c3, c4 = st.columns(4)

        with c1:
            stat_card("Rows", f"{planning_kpis['total_orders']:,}")
        with c2:
            stat_card("Same Day", f"{planning_kpis['same_day_orders']:,}")
        with c3:
            stat_card("Next Day", f"{planning_kpis['next_day_orders']:,}")
        with c4:
            stat_card("Duplicates", f"{metrics['duplicates']:,}")

        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

        section_title("Executive Charts")

        col_chart_1, col_chart_2 = st.columns([1, 1.4])

        with col_chart_1:
            planning_pie_fig = charts_service.build_planning_pie_chart(daily_status_df)
            st.plotly_chart(planning_pie_fig, use_container_width=True)

        with col_chart_2:
            client_planning_bar_fig = charts_service.build_client_planning_stacked_bar(daily_status_df)
            st.plotly_chart(client_planning_bar_fig, use_container_width=True)

        section_title("Orders by Status")
        order_status_bar_fig = charts_service.build_order_status_bar_chart(daily_status_df)
        st.plotly_chart(order_status_bar_fig, use_container_width=True)

        section_title("Planning Summary by Client and Order Status")
        planning_summary_df = data_analysis.build_planning_summary(daily_status_df)
        st.dataframe(planning_summary_df, use_container_width=True)

        section_title("Planning Totals by Client")
        planning_totals_df = data_analysis.build_planning_totals(daily_status_df)

        left, right = st.columns([1.1, 1])

        with left:
            st.dataframe(planning_totals_df, use_container_width=True)

        with right:
            st.markdown(
                """
                <div class="qct-panel">
                    <h3 class="qct-panel-title">Operational Summary</h3>
                    <p class="qct-text">
                        This dashboard excludes CANCELLED and DESPATCHED orders from the operational view.
                    </p>
                    <p class="qct-text">
                        Included visuals:
                    </p>
                    <ul class="qct-list">
                        <li>Planning participation pie chart</li>
                        <li>Stacked bar chart by client</li>
                        <li>Bar chart by order status</li>
                        <li>Pivot summary by client, planning and status</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True
            )

        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

        section_title("Daily Status")
        st.dataframe(daily_status_df, use_container_width=True)

        section_title("Dataset Structure")
        schema_df = file_service.build_schema_dataframe(dataframe)
        st.dataframe(schema_df, use_container_width=True)

        daily_status_csv = daily_status_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Daily Status",
            data=daily_status_csv,
            file_name="Daily_Status.csv",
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