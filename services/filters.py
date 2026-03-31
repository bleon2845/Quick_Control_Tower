import pandas as pd


def apply_analysis_filters(
    dataframe: pd.DataFrame,
    month_filter: str = "All",
    client_filter: str = "All",
    period_filter: str = "All"
) -> pd.DataFrame:
    df = dataframe.copy()

    if "CREATION_DATE" in df.columns:
        df["CREATION_DATE"] = pd.to_datetime(df["CREATION_DATE"], errors="coerce")

    if month_filter != "All" and "CREATION_DATE" in df.columns:
        month_map = {
            "January": 1,
            "February": 2,
            "March": 3,
            "April": 4,
            "May": 5,
            "June": 6,
            "July": 7,
            "August": 8,
            "September": 9,
            "October": 10,
            "November": 11,
            "December": 12,
        }
        selected_month = month_map.get(month_filter)
        if selected_month:
            df = df[df["CREATION_DATE"].dt.month == selected_month]

    if client_filter != "All":
        if "COMPANY_NAME" in df.columns:
            df = df[
                df["COMPANY_NAME"]
                .astype("string")
                .str.upper()
                .str.strip() == client_filter.upper()
            ]# This filter not fix because the file don't have more clients, but if the file have more clients, I shlould use change the column COMPANY_NAME

    if period_filter != "All" and "CREATION_DATE" in df.columns:
        quarter_map = {
            "Q1": [1, 2, 3],
            "Q2": [4, 5, 6],
            "Q3": [7, 8, 9],
            "Q4": [10, 11, 12],
        }
        selected_months = quarter_map.get(period_filter)
        if selected_months:
            df = df[df["CREATION_DATE"].dt.month.isin(selected_months)]

    return df