import pandas as pd

# Filters applied to KPI analytics DataFrames (Inbound/Outbound API and shared services).
def apply_analysis_filters(
    dataframe: pd.DataFrame,
    month_filter: str = "All",
    client_filter: str = "All",
    period_filter: str = "All",
    date_column: str = "CREATION_DATE",
    client_column: str = "COMPANY_NAME",
    year_filter: str = "All",
    date_dayfirst: bool = True,
) -> pd.DataFrame:
    df = dataframe.copy()

    if date_column in df.columns:
        df[date_column] = pd.to_datetime(
            df[date_column], errors="coerce", dayfirst=date_dayfirst
        )

    if year_filter != "All" and date_column in df.columns:
        try:
            year_value = int(year_filter)
        except (TypeError, ValueError):
            year_value = None
        if year_value is not None:
            date_series = df[date_column]
            valid_dates = date_series.notna()
            year_match = date_series.dt.year == year_value
            df = df[valid_dates & year_match]

    if month_filter != "All" and date_column in df.columns:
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
            df = df[df[date_column].dt.month == selected_month]

    if client_filter != "All" and client_column in df.columns:
        df = df[
            df[client_column]
            .astype("string")
            .str.upper()
            .str.strip() == client_filter.upper()
        ]

    if period_filter != "All" and date_column in df.columns:
        quarter_map = {
            "Q1": [1, 2, 3],
            "Q2": [4, 5, 6],
            "Q3": [7, 8, 9],
            "Q4": [10, 11, 12],
        }
        selected_months = quarter_map.get(period_filter)
        if selected_months:
            df = df[df[date_column].dt.month.isin(selected_months)]

    return df