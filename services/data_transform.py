import pandas as pd


SPECIAL_CLIENTS = {"BENECASA", "LANDERS"}


def _parse_mintsoft_datetime(series: pd.Series) -> pd.Series:
    cleaned_series = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )

    return pd.to_datetime(
        cleaned_series,
        format="%m/%d/%Y %I:%M:%S %p",
        errors="coerce"
    )

def add_planning_column(dataframe: pd.DataFrame) -> pd.DataFrame:
    df = dataframe.copy()

    at_new_date = _parse_mintsoft_datetime(df["At New Date"])
    required_despatch_date = _parse_mintsoft_datetime(df["Required Despatch Date"])

    client_short_name = (
        df["ClientShortName"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    today = pd.Timestamp.now().normalize()
    today_at_8am = today + pd.Timedelta(hours=8)

    is_special_client = client_short_name.isin(SPECIAL_CLIENTS)

    # Regla general usando "At New Date"
    general_planning = pd.Series("Next Day", index=df.index)
    general_planning.loc[at_new_date.isna()] = "Same Day"
    general_planning.loc[at_new_date <= today_at_8am] = "Same Day"

    # Regla especial para BENECASA y LANDERS usando "Required Despatch Date"
    special_planning = pd.Series("Next Day", index=df.index)
    special_planning.loc[required_despatch_date < today] = "Same Day"
    special_planning.loc[required_despatch_date.isna()] = "Next Day"

    df["Planning"] = general_planning
    df.loc[is_special_client, "Planning"] = special_planning.loc[is_special_client]

    return df