import pandas as pd


def calculate_unique_orders(dataframe: pd.DataFrame, column_name: str = "ORDER_NUMBER") -> int:

    unique_orders = dataframe[column_name].dropna().nunique()

    return int(unique_orders)

def calculate_fillrate(df):

    total_orders = df["ORDER_NUMBER"].nunique()
    dispatched_orders = df[df["ORDER_STATUS"].str.upper() == "DESPATCHED"]["ORDER_NUMBER"].nunique()

    fill_rate = 0

    if total_orders > 0:
        fill_rate = round((dispatched_orders / total_orders) * 100, 1)

    return {
        "fill_rate": fill_rate,
        "dispatched_orders": dispatched_orders,
        "total_orders": total_orders
    }

def calculate_days_process(df: pd.DataFrame) -> dict:
    if "DAYS_PROCESS" not in df.columns:
        raise ValueError("Column DAYS_PROCESS not found")

    series = pd.to_numeric(df["DAYS_PROCESS"], errors="coerce").dropna()

    if len(series) == 0:
        return {
            "average_days": 0,
            "median_days": 0
        }

    average_days = round(series.mean(), 2)
    median_days = round(series.median(), 2)

    return {
        "average_days": average_days,
        "median_days": median_days
    }

def calculate_days_takt(df: pd.DataFrame) -> dict:
    df = df.copy()
    df["CREATION_DATE"] = pd.to_datetime(df["CREATION_DATE"], errors="coerce")

    total_orders = df["ORDER_NUMBER"].nunique()

    start_date = df["CREATION_DATE"].min()
    end_date = df["CREATION_DATE"].max()

    if pd.isna(start_date) or pd.isna(end_date):
        return {
            "takt_time": 0,
            "total_orders": total_orders,
            "available_days": 0
        }

    all_dates = pd.date_range(start=start_date, end=end_date)
    working_days = all_dates[all_dates.weekday < 5]
    available_days = len(working_days)

    takt_time = 0
    if total_orders > 0:
        takt_time = round(available_days / total_orders, 2)

    return {
        "takt_time": takt_time,
        "total_orders": total_orders,
        "available_days": available_days
    }

def calculate_ct_efficiency(df: pd.DataFrame) -> dict:
    process_metrics = calculate_days_process(df)
    takt_metrics = calculate_days_takt(df)

    average_days = process_metrics["average_days"]
    takt_time = takt_metrics["takt_time"]

    ct_tt_ratio = 0
    if takt_time > 0:
        ct_tt_ratio = round(average_days / takt_time, 2)

    return {
        "ct_tt_ratio": ct_tt_ratio,
    }

def calculate_days_packed(df: pd.DataFrame) -> dict:
    if "DAYS_PACKED" not in df.columns:
        raise ValueError("Column DAYS_PACKED not found")

    series = pd.to_numeric(df["DAYS_PACKED"], errors="coerce").dropna()

    if len(series) == 0:
        return {
            "average_days_packed": 0,
            "median_days_packed": 0
        }

    average_days_packed = round(series.mean(), 2)
    median_days_packed = round(series.median(), 2)

    return {
        "average_days_packed": average_days_packed,
        "median_days_packed": median_days_packed
    }

def calculate_value_nva(df: pd.DataFrame) -> dict:

    process_metrics = calculate_days_process(df)
    packed_metrics = calculate_days_packed(df)

    total_cycle_time = process_metrics["average_days"]
    packed_time = packed_metrics["average_days_packed"]

    if total_cycle_time == 0:
        return {
            "value_pct": 0,
            "nva_pct": 0
        }

    value_pct = round((packed_time / total_cycle_time) * 100, 1)
    nva_pct = round(100 - value_pct, 1)

    return {
        "value_pct": value_pct,
        "nva_pct": nva_pct
    }

def calculate_days_stage(df: pd.DataFrame) -> dict:
    if "DAYS_STAGE" not in df.columns:
        raise ValueError("Column DAYS_STAGE not found")

    series = pd.to_numeric(df["DAYS_STAGE"], errors="coerce").dropna()

    if len(series) == 0:
        return {
            "average_days_stage": 0,
            "median_days_stage": 0
        }

    average_days_stage = round(series.mean(), 2)
    median_days_stage = round(series.median(), 2)

    return {
        "average_days_stage": average_days_stage,
        "median_days_stage": median_days_stage
    }

def calculate_pending_units(df: pd.DataFrame) -> int:

    status = df["ORDER_STATUS"].astype(str).str.upper().str.strip()

    df_pending = df[
        (status != "DESPATCHED") &
        (status != "CANCELLED")
    ]

    df_pending["PRODUCT_QTY"] = pd.to_numeric(df_pending["PRODUCT_QTY"], errors="coerce")

    total_units = df_pending["PRODUCT_QTY"].sum()

    return float(total_units)
