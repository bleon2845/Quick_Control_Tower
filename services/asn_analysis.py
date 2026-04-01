import pandas as pd


def build_asn_summary_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "ASNID",
        "POREFERENCE",
        "ESTIMATEDDELIVERY",
        "BOOKEDINCOMMENT",
        "SKU",
        "QUANTITYEXPECTED",
        "QUANTITYBOOKED",
        "QUANTITYEXPECTEDLEFT",
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["QUANTITYEXPECTED"] = pd.to_numeric(working_df["QUANTITYEXPECTED"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)
    working_df["QUANTITYEXPECTEDLEFT"] = pd.to_numeric(working_df["QUANTITYEXPECTEDLEFT"], errors="coerce").fillna(0)

    summary_df = (
        working_df
        .groupby(
            ["ASNID", "POREFERENCE", "ESTIMATEDDELIVERY", "BOOKEDINCOMMENT"],
            dropna=False,
            as_index=False
        )
        .agg(
            SKU=("SKU", "count"),
            QUANTITYEXPECTED=("QUANTITYEXPECTED", "sum"),
            QUANTITYBOOKED=("QUANTITYBOOKED", "sum"),
            QUANTITYEXPECTEDLEFT=("QUANTITYEXPECTEDLEFT", "sum"),
        )
    )

    return summary_df

def add_days_receiving_column(df: pd.DataFrame) -> pd.DataFrame:
    working_df = df.copy()

    working_df["ESTIMATEDDELIVERY"] = pd.to_datetime(working_df["ESTIMATEDDELIVERY"], errors="coerce").dt.normalize()
    working_df["BOOKEDINCOMMENT"] = pd.to_datetime(working_df["BOOKEDINCOMMENT"], errors="coerce").dt.normalize()

    working_df["DAYS_RECEIVING"] = (
        working_df["BOOKEDINCOMMENT"] - working_df["ESTIMATEDDELIVERY"]
    ).dt.days

    return working_df


def calculate_days_receiving_metrics(df: pd.DataFrame) -> dict:
    if "DAYS_RECEIVING" not in df.columns:
        raise ValueError("Column DAYS_RECEIVING not found")

    series = pd.to_numeric(df["DAYS_RECEIVING"], errors="coerce").dropna()

    if series.empty:
        return {
            "average_days_receiving": 0,
            "median_days_receiving": 0
        }

    return {
        "average_days_receiving": round(series.mean(), 2),
        "median_days_receiving": round(series.median(), 2)
    }

def add_ontime_column(df: pd.DataFrame, target_days: int = 1) -> pd.DataFrame:
    working_df = df.copy()

    if "DAYS_RECEIVING" not in working_df.columns:
        raise ValueError("Column DAYS_RECEIVING not found")

    days_receiving = pd.to_numeric(working_df["DAYS_RECEIVING"], errors="coerce")

    working_df["ONTIME"] = None
    working_df.loc[days_receiving <= target_days, "ONTIME"] = "Cumple"
    working_df.loc[days_receiving > target_days, "ONTIME"] = "Incumple"

    return working_df

def calculate_ontime_summary(df: pd.DataFrame) -> dict:
    required_columns = ["ASNID", "ONTIME"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df["ONTIME"] = working_df["ONTIME"].astype("string").str.strip()

    total_orders = int(working_df["ASNID"].nunique())

    def build_metrics(status_name: str) -> dict:
        df_status = working_df[working_df["ONTIME"] == status_name]
        orders_count = int(df_status["ASNID"].nunique())
        percentage = round((orders_count / total_orders) * 100, 1) if total_orders > 0 else 0

        return {
            "orders_count": orders_count,
            "percentage": percentage
        }

    return {
        "total_orders": total_orders,
        "cumple": build_metrics("Cumple"),
        "incumple": build_metrics("Incumple")
    }

def calculate_ontime_complexity_summary(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ASNID", "ONTIME", "SKU", "QUANTITYBOOKED"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df["SKU"] = pd.to_numeric(working_df["SKU"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    summary_df = (
        working_df
        .groupby("ONTIME", as_index=False)
        .agg(
            AVG_LINES=("SKU", "mean"),
            AVG_UNITS=("QUANTITYBOOKED", "mean"),
            ORDERS=("ASNID", "nunique")
        )
    )

    summary_df["AVG_LINES"] = summary_df["AVG_LINES"].round(2)
    summary_df["AVG_UNITS"] = summary_df["AVG_UNITS"].round(2)

    return summary_df

def add_receiving_quantity_columns(df: pd.DataFrame) -> pd.DataFrame:
    working_df = df.copy()

    working_df["QUANTITYEXPECTED"] = pd.to_numeric(working_df["QUANTITYEXPECTED"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    working_df["QUANTITYPENDING"] = working_df["QUANTITYEXPECTED"] - working_df["QUANTITYBOOKED"]

    working_df["RECEIVED_PCT"] = 0
    valid_mask = working_df["QUANTITYEXPECTED"] > 0
    working_df.loc[valid_mask, "RECEIVED_PCT"] = (
        working_df.loc[valid_mask, "QUANTITYBOOKED"] /
        working_df.loc[valid_mask, "QUANTITYEXPECTED"] * 100
    ).round(1)

    return working_df

def calculate_pending_receiving_metrics(df: pd.DataFrame) -> dict:
    required_columns = ["QUANTITYPENDING", "QUANTITYEXPECTED", "QUANTITYBOOKED"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["QUANTITYPENDING"] = pd.to_numeric(working_df["QUANTITYPENDING"], errors="coerce").fillna(0)
    working_df["QUANTITYEXPECTED"] = pd.to_numeric(working_df["QUANTITYEXPECTED"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    pending_units = working_df["QUANTITYPENDING"].sum()
    expected_units = working_df["QUANTITYEXPECTED"].sum()
    booked_units = working_df["QUANTITYBOOKED"].sum()

    pending_pct = 0
    received_pct = 0

    if expected_units > 0:
        pending_pct = round((pending_units / expected_units) * 100, 1)
        received_pct = round((booked_units / expected_units) * 100, 1)

    return {
        "pending_units": round(pending_units, 2),
        "pending_pct": pending_pct,
        "received_units": round(booked_units, 2),
        "received_pct": received_pct
    }

def calculate_monthly_receiving_status(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ESTIMATEDDELIVERY", "QUANTITYPENDING", "QUANTITYBOOKED"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df["ESTIMATEDDELIVERY"] = pd.to_datetime(working_df["ESTIMATEDDELIVERY"], errors="coerce")
    working_df = working_df.dropna(subset=["ESTIMATEDDELIVERY"])

    working_df["MONTH"] = working_df["ESTIMATEDDELIVERY"].dt.to_period("M").astype(str)

    monthly_df = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            PENDING_UNITS=("QUANTITYPENDING", "sum"),
            RECEIVED_UNITS=("QUANTITYBOOKED", "sum"),
        )
    )

    monthly_df["TOTAL_UNITS"] = monthly_df["PENDING_UNITS"] + monthly_df["RECEIVED_UNITS"]
    monthly_df["PENDING_PCT"] = 0
    monthly_df["RECEIVED_PCT"] = 0

    valid_mask = monthly_df["TOTAL_UNITS"] > 0
    monthly_df.loc[valid_mask, "PENDING_PCT"] = (
        monthly_df.loc[valid_mask, "PENDING_UNITS"] /
        monthly_df.loc[valid_mask, "TOTAL_UNITS"] * 100
    ).round(1)

    monthly_df.loc[valid_mask, "RECEIVED_PCT"] = (
        monthly_df.loc[valid_mask, "RECEIVED_UNITS"] /
        monthly_df.loc[valid_mask, "TOTAL_UNITS"] * 100
    ).round(1)

    return monthly_df

def calculate_asn_volume_by_period(
    df: pd.DataFrame,
    date_column: str = "ESTIMATEDDELIVERY",
    period: str = "day"
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["PERIOD", "ORDERS", "LINES", "UNITS"])

    required_columns = [date_column, "ASNID", "SKU", "QUANTITYBOOKED"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df = working_df.dropna(subset=[date_column])

    period = str(period).lower().strip()

    if period == "day":
        working_df["PERIOD"] = working_df[date_column].dt.strftime("%Y-%m-%d")
    elif period == "week":
        iso = working_df[date_column].dt.isocalendar()
        working_df["PERIOD"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    elif period == "month":
        working_df["PERIOD"] = working_df[date_column].dt.to_period("M").astype(str)
    else:
        raise ValueError("period must be 'day', 'week', or 'month'")

    volume_df = (
        working_df
        .groupby("PERIOD", as_index=False)
        .agg(
            ORDERS=("ASNID", "nunique"),
            LINES=("SKU", "sum"),
            UNITS=("QUANTITYBOOKED", "sum"),
        )
    )

    return volume_df


