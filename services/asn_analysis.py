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

    working_df["ESTIMATEDDELIVERY"] = pd.to_datetime(
        working_df["ESTIMATEDDELIVERY"],
        errors="coerce"
    )

    working_df = working_df.dropna(subset=["ESTIMATEDDELIVERY"])

    # 👉 CAMBIO AQUÍ
    working_df["MONTH"] = working_df["ESTIMATEDDELIVERY"].dt.month_name()

    monthly_df = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            PENDING_UNITS=("QUANTITYPENDING", "sum"),
            RECEIVED_UNITS=("QUANTITYBOOKED", "sum"),
        )
    )

    # 👉 ORDEN CORRECTO
    month_order = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]

    monthly_df["MONTH"] = pd.Categorical(
        monthly_df["MONTH"],
        categories=month_order,
        ordered=True
    )

    monthly_df = monthly_df.sort_values("MONTH")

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


def calculate_monthly_receiving_complexity(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ESTIMATEDDELIVERY", "ASNID", "SKU", "QUANTITYBOOKED"]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["ESTIMATEDDELIVERY"] = pd.to_datetime(
        working_df["ESTIMATEDDELIVERY"],
        errors="coerce"
    )

    working_df["SKU"] = pd.to_numeric(working_df["SKU"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    working_df = working_df.dropna(subset=["ESTIMATEDDELIVERY"])

    working_df["MONTH"] = working_df["ESTIMATEDDELIVERY"].dt.month_name()

    monthly_df = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            AVG_LINES_PER_ORDER=("SKU", "mean"),
            AVG_UNITS_PER_ORDER=("QUANTITYBOOKED", "mean"),
            ORDERS=("ASNID", "nunique")
        )
    )

    month_order = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]

    monthly_df["MONTH"] = pd.Categorical(
        monthly_df["MONTH"],
        categories=month_order,
        ordered=True
    )

    monthly_df = monthly_df.sort_values("MONTH")

    monthly_df["AVG_LINES_PER_ORDER"] = monthly_df["AVG_LINES_PER_ORDER"].round(2)
    monthly_df["AVG_UNITS_PER_ORDER"] = monthly_df["AVG_UNITS_PER_ORDER"].round(2)

    return monthly_df

def calculate_monthly_ontime_trend(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["ESTIMATEDDELIVERY", "ASNID", "ONTIME"]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["ESTIMATEDDELIVERY"] = pd.to_datetime(
        working_df["ESTIMATEDDELIVERY"],
        errors="coerce"
    )

    working_df["ONTIME"] = (
        working_df["ONTIME"]
        .astype("string")
        .str.strip()
    )

    working_df = working_df.dropna(subset=["ESTIMATEDDELIVERY"])

    working_df["MONTH"] = working_df["ESTIMATEDDELIVERY"].dt.month_name()

    monthly_base = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            TOTAL_ORDERS=("ASNID", "nunique")
        )
    )

    cumple_df = (
        working_df[working_df["ONTIME"] == "Cumple"]
        .groupby("MONTH", as_index=False)
        .agg(CUMPLE_ORDERS=("ASNID", "nunique"))
    )

    incumple_df = (
        working_df[working_df["ONTIME"] == "Incumple"]
        .groupby("MONTH", as_index=False)
        .agg(INCUMPLE_ORDERS=("ASNID", "nunique"))
    )

    monthly_df = monthly_base.merge(cumple_df, on="MONTH", how="left")
    monthly_df = monthly_df.merge(incumple_df, on="MONTH", how="left")

    monthly_df["CUMPLE_ORDERS"] = monthly_df["CUMPLE_ORDERS"].fillna(0)
    monthly_df["INCUMPLE_ORDERS"] = monthly_df["INCUMPLE_ORDERS"].fillna(0)

    monthly_df["ONTIME_PCT"] = 0
    monthly_df["INCUMPLE_PCT"] = 0

    valid_mask = monthly_df["TOTAL_ORDERS"] > 0

    monthly_df.loc[valid_mask, "ONTIME_PCT"] = (
        monthly_df.loc[valid_mask, "CUMPLE_ORDERS"] /
        monthly_df.loc[valid_mask, "TOTAL_ORDERS"] * 100
    ).round(1)

    monthly_df.loc[valid_mask, "INCUMPLE_PCT"] = (
        monthly_df.loc[valid_mask, "INCUMPLE_ORDERS"] /
        monthly_df.loc[valid_mask, "TOTAL_ORDERS"] * 100
    ).round(1)

    month_order = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]

    monthly_df["MONTH"] = pd.Categorical(
        monthly_df["MONTH"],
        categories=month_order,
        ordered=True
    )

    monthly_df = monthly_df.sort_values("MONTH")

    return monthly_df

def calculate_asn_heatmap_patterns(df: pd.DataFrame,date_column: str = "ESTIMATEDDELIVERY") -> dict:
    required_columns = [
        date_column,
        "ASNID",
        "SKU",
        "QUANTITYBOOKED",
        "QUANTITYEXPECTED",
        "QUANTITYBOOKED"
    ]

    if df is None or df.empty:
        empty_df = pd.DataFrame()
        return {
            "week_day": empty_df,
            "month_day": empty_df
        }

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df["SKU"] = pd.to_numeric(working_df["SKU"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    # Si existe pallets en ASN úsalo; si no, crea 0
    if "PALLETS_QUANTITY" in working_df.columns:
        working_df["PALLETS_QUANTITY"] = pd.to_numeric(
            working_df["PALLETS_QUANTITY"],
            errors="coerce"
        ).fillna(0)
    else:
        working_df["PALLETS_QUANTITY"] = 0

    working_df = working_df.dropna(subset=[date_column]).reset_index(drop=True)

    if working_df.empty:
        empty_df = pd.DataFrame()
        return {
            "week_day": empty_df,
            "month_day": empty_df
        }

    iso = working_df[date_column].dt.isocalendar()

    working_df["YEAR_WEEK"] = (
        iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    )

    working_df["MONTH"] = working_df[date_column].dt.month_name()

    weekday_map = {
        0: "Monday",
        1: "Tuesday",
        2: "Wednesday",
        3: "Thursday",
        4: "Friday",
        5: "Saturday",
        6: "Sunday",
    }

    working_df["WEEKDAY_NUM"] = working_df[date_column].dt.weekday
    working_df["WEEKDAY"] = working_df["WEEKDAY_NUM"].map(weekday_map)

    # Semana x día
    week_day_df = (
        working_df
        .groupby(["YEAR_WEEK", "WEEKDAY_NUM", "WEEKDAY"], as_index=False)
        .agg(
            ORDERS=("ASNID", "nunique"),
            LINES=("SKU", "sum"),
            UNITS=("QUANTITYBOOKED", "sum"),
            PALLETS=("PALLETS_QUANTITY", "sum"),
            DATE_FROM=(date_column, "min"),
            DATE_TO=(date_column, "max"),
        )
        .sort_values(["YEAR_WEEK", "WEEKDAY_NUM"])
        .reset_index(drop=True)
    )

    week_day_df["DATE_HOVER"] = week_day_df["DATE_FROM"].dt.strftime("%d/%m/%Y")

    # Mes x día
    month_order = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]

    working_df["MONTH"] = pd.Categorical(
        working_df["MONTH"],
        categories=month_order,
        ordered=True
    )

    month_day_df = (
        working_df
        .groupby(["MONTH", "WEEKDAY_NUM", "WEEKDAY"], as_index=False, observed=True)
        .agg(
            ORDERS=("ASNID", "nunique"),
            LINES=("SKU", "sum"),
            UNITS=("QUANTITYBOOKED", "sum"),
            PALLETS=("PALLETS_QUANTITY", "sum"),
            DATE_FROM=(date_column, "min"),
            DATE_TO=(date_column, "max"),
        )
        .sort_values(["MONTH", "WEEKDAY_NUM"])
        .reset_index(drop=True)
    )

    month_day_df["DATE_HOVER"] = (
        month_day_df["DATE_FROM"].dt.strftime("%d/%m/%Y")
        + " - " +
        month_day_df["DATE_TO"].dt.strftime("%d/%m/%Y")
    )

    week_day_df = week_day_df.drop(columns=["WEEKDAY_NUM"])
    month_day_df = month_day_df.drop(columns=["WEEKDAY_NUM"])

    return {
        "week_day": week_day_df,
        "month_day": month_day_df
    }

def calculate_asn_heatmap_totals(df: pd.DataFrame) -> dict:
    required_columns = [
        "ASNID",
        "SKU",
        "QUANTITYBOOKED"
    ]

    if df is None or df.empty:
        return {
            "units": 0,
            "orders": 0,
            "lines": 0,
            "pallets": 0
        }

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["SKU"] = pd.to_numeric(working_df["SKU"], errors="coerce").fillna(0)
    working_df["QUANTITYBOOKED"] = pd.to_numeric(working_df["QUANTITYBOOKED"], errors="coerce").fillna(0)

    if "PALLETS_QUANTITY" in working_df.columns:
        working_df["PALLETS_QUANTITY"] = pd.to_numeric(
            working_df["PALLETS_QUANTITY"],
            errors="coerce"
        ).fillna(0)
    else:
        working_df["PALLETS_QUANTITY"] = 0

    return {
        "units": int(round(working_df["QUANTITYBOOKED"].sum(), 0)),
        "orders": int(working_df["ASNID"].nunique()),
        "lines": int(round(working_df["SKU"].sum(), 0)),
        "pallets": int(round(working_df["PALLETS_QUANTITY"].sum(), 0))
    }


# NEW FUNCTIONS TO INBOUND_CLIENT_KPIS.py ===================================================================================================================

# Funtion to calculate count and sum of columns
def calculate_poreference_on_time_summary(
    df: pd.DataFrame,
    order_column: str = "POREFERENCE",
    status_column: str = "ON_TIME",
    type_column: str = "TYPE",
) -> dict:
    required_columns = [order_column, status_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df = working_df.dropna(subset=[order_column])
    working_df[order_column] = working_df[order_column].astype("string").str.strip()
    working_df = working_df[working_df[order_column] != ""]

    valid_statuses = {"ON TIME", "LATE"}# "ON TIME" or "LATE"

    working_df = working_df[working_df[status_column].isin(valid_statuses)]
    if working_df.empty:
        return {
            "total_orders": 0,
            "on_time_orders": 0,
            "late_orders": 0,
            "on_time_pct": 0,
            "late_pct": 0,
            "quantity_expected": 0,
            "quantity_received": 0,
            "quantity_pending": 0,
            "total_lines": 0,
        }

    for quantity_column in ["QUANTITYEXPECTED", "QUANTITYBOOKED", "QUANTITYEXPECTEDLEFT"]:
        if quantity_column in working_df.columns:
            working_df[quantity_column] = pd.to_numeric(
                working_df[quantity_column],
                errors="coerce"
            ).fillna(0)

    working_df[status_column] = (
        working_df[status_column]
        .astype("string")
        .str.upper()
        .str.strip()
    )

    if type_column in working_df.columns:
        working_df[type_column] = (
            working_df[type_column]
            .astype("string")
            .str.upper()
            .str.strip()
        )

    def resolve_order_status(status_series: pd.Series) -> str | None:
        statuses = set(status_series.dropna().tolist())
        if "LATE" in statuses:
            return "Late"
        if "ON TIME" in statuses:
            return "On Time"
        return None

    order_level_df = (
        working_df
        .groupby(order_column, as_index=False, dropna=False)
        .agg(
            ORDER_STATUS=(status_column, resolve_order_status),
        )
    )

    total_orders = int(order_level_df[order_column].nunique())
    on_time_orders = int((order_level_df["ORDER_STATUS"] == "On Time").sum())
    late_orders = int((order_level_df["ORDER_STATUS"] == "Late").sum())

    on_time_pct = round((on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    late_pct = round((late_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    quantity_expected = float(working_df["QUANTITYEXPECTED"].sum()) if "QUANTITYEXPECTED" in working_df.columns else 0
    quantity_received = float(working_df["QUANTITYBOOKED"].sum()) if "QUANTITYBOOKED" in working_df.columns else 0
    quantity_pending = float(working_df["QUANTITYEXPECTEDLEFT"].sum()) if "QUANTITYEXPECTEDLEFT" in working_df.columns else 0
    total_lines = int(working_df["SKU"].notna().sum()) if "SKU" in working_df.columns else 0


    return {
        "total_orders": total_orders,
        "on_time_orders": on_time_orders,
        "late_orders": late_orders,
        "on_time_pct": on_time_pct,
        "late_pct": late_pct,
        "quantity_expected": round(quantity_expected, 2),
        "quantity_received": round(quantity_received, 2),
        "quantity_pending": round(quantity_pending, 2),
        "total_lines": total_lines,
    }
