import pandas as pd


SPECIAL_CLIENTS = {"BENECASA", "LANDERS"}
REQUIRED_PLANNING_COLUMNS = ["At New Date", "Required Despatch Date", "ClientShortName"]


def _parse_mintsoft_datetime(series: pd.Series) -> pd.Series:
    cleaned_series = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    )

    return pd.to_datetime(
        cleaned_series,
        errors="coerce"
    )


def add_planning_column(dataframe: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [col for col in REQUIRED_PLANNING_COLUMNS if col not in dataframe.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns for Planning logic: {missing_columns}")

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

    # =========================
    # Regla general
    # =========================
    general_planning = pd.Series("Next Day", index=df.index, dtype="string")
    general_planning.loc[at_new_date.isna()] = "Same Day"
    general_planning.loc[at_new_date <= today_at_8am] = "Same Day"

    # =========================
    # Regla especial BENECASA / LANDERS
    # Required Despatch Date:
    # - vacío -> Next Day
    # - <= hoy -> Same Day
    # - > hoy -> Next Day
    # =========================
    required_despatch_date_only = required_despatch_date.dt.normalize()

    special_planning = pd.Series("Next Day", index=df.index, dtype="string")
    special_planning.loc[required_despatch_date_only.notna() & (required_despatch_date_only <= today)] = "Same Day"
    special_planning.loc[required_despatch_date_only.isna()] = "Next Day"

    df["Planning"] = general_planning
    df.loc[is_special_client, "Planning"] = special_planning.loc[is_special_client]

    return df