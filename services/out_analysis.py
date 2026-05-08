import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def calculate_orders(df):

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

def calculate_orders_cancelled(df: pd.DataFrame)-> dict:

    total_orders = df["ORDER_NUMBER"].nunique()
    cancelled_orders = df[df["ORDER_STATUS"].str.upper() == "CANCELLED"]["ORDER_NUMBER"].nunique()

    cancellation_rate = 0

    if total_orders > 0:
        cancellation_rate = round((cancelled_orders / total_orders) * 100, 1)

    return {
        "cancellation_rate": cancellation_rate,
        "cancelled_orders": cancelled_orders,
        "total_orders": total_orders
        }

def calculate_pending_orders(df: pd.DataFrame) -> dict:
    required_columns = ["ORDER_NUMBER", "ORDER_STATUS"]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["ORDER_STATUS"] = (
        working_df["ORDER_STATUS"]
        .astype("string")
        .str.upper()
        .str.strip()
    )

    # Filtrar pendientes
    df_pending = working_df[
        ~working_df["ORDER_STATUS"].isin(["DESPATCHED", "CANCELLED"])
    ]

    pending_orders = df_pending["ORDER_NUMBER"].nunique()
    total_orders = working_df["ORDER_NUMBER"].nunique()

    percentage = 0
    if total_orders > 0:
        percentage = round((pending_orders / total_orders) * 100, 1)

    return {
        "pending_orders": pending_orders,
        "total_orders": total_orders,
        "percentage": percentage
    }

# Function to calculate lead time metrics (average and median) for process, packed and stage times
def calculate_lead_time(df: pd.DataFrame) -> dict: 

    required_columns = ["CREATION_DATE", "PACKED_DATE", "DESPATCH_DATE", "ORDER_STATUS"]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    working_df = df.copy()

    # Normalizar status
    working_df["ORDER_STATUS"] = (
        working_df["ORDER_STATUS"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    # Filtrar solo DESPATCHED
    working_df = working_df[working_df["ORDER_STATUS"] == "DESPATCHED"]

    # Convertir fechas
    working_df["CREATION_DATE"] = pd.to_datetime(working_df["CREATION_DATE"], errors="coerce")
    working_df["PACKED_DATE"] = pd.to_datetime(working_df["PACKED_DATE"], errors="coerce")
    working_df["DESPATCH_DATE"] = pd.to_datetime(working_df["DESPATCH_DATE"], errors="coerce")

    # Normalizar fechas (evita errores por horas)
    creation = working_df["CREATION_DATE"].dt.normalize()
    packed = working_df["PACKED_DATE"].dt.normalize()
    despatch = working_df["DESPATCH_DATE"].dt.normalize()

    # =========================
    # Cálculos
    # =========================

    # Lead Time total
    lead_time = (despatch - creation).dt.days

    # Stage (Packed → Despatch)
    stage_time = (despatch - packed).dt.days

    # Picking (Creation → Packed)
    picking_time = (packed - creation).dt.days

    # Limpiar valores inválidos
    lead_time = pd.to_numeric(lead_time, errors="coerce").dropna()
    stage_time = pd.to_numeric(stage_time, errors="coerce").dropna()
    picking_time = pd.to_numeric(picking_time, errors="coerce").dropna()

    # =========================
    # Resultados
    # =========================

    def build_metrics(series):
        if len(series) == 0:
            return {"avg": 0, "median": 0}
        return {
            "avg": round(series.mean(), 2),
            "median": round(series.median(), 2)
        }

    return {
        "lead_time": build_metrics(lead_time),
        "stage_time": build_metrics(stage_time),
        "picking_time": build_metrics(picking_time)
    }

def calculate_otif_summary(df: pd.DataFrame) -> dict:
    required_columns = ["ORDER_NUMBER", "OTIF_STATUS", "PRODUCT_QTY", "PRODUCT_SKU"]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["OTIF_STATUS"] = (
        working_df["OTIF_STATUS"]
        .astype("string")
        .str.strip()
    )

    working_df["PRODUCT_QTY"] = pd.to_numeric(
        working_df["PRODUCT_QTY"],
        errors="coerce"
    ).fillna(0)

    working_df["PRODUCT_SKU"] = pd.to_numeric(
        working_df["PRODUCT_SKU"],
        errors="coerce"
    ).fillna(0)

    total_orders = int(working_df["ORDER_NUMBER"].nunique())

    def otif_status_metrics(status_name: str) -> dict:
        df_status = working_df[working_df["OTIF_STATUS"] == status_name]

        orders_count = int(df_status["ORDER_NUMBER"].nunique())
        total_units = float(df_status["PRODUCT_QTY"].sum())
        total_lines = float(df_status["PRODUCT_SKU"].sum())

        avg_units_per_order = 0
        avg_lines_per_order = 0
        percentage = 0

        if orders_count > 0:
            avg_units_per_order = round(total_units / orders_count, 2)
            avg_lines_per_order = round(total_lines / orders_count, 2)

        if total_orders > 0:
            percentage = round((orders_count / total_orders) * 100, 1)

        return {
            "orders_count": orders_count,
            "total_units": round(total_units, 2),
            "total_lines": round(total_lines, 2),
            "avg_units_per_order": avg_units_per_order,
            "avg_lines_per_order": avg_lines_per_order,
            "percentage": percentage,
        }

    return {
        "total_orders": total_orders,
        "cumple": otif_status_metrics("Cumple"),
        "incumple": otif_status_metrics("Incumple"),
    }

def create_summary(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    group_cols = [
        "ORDER_NUMBER",
        "COMPANY_NAME",
        "ORDER_STATUS",
        "CREATION_DATE",
        "PACKED_DATE",
        "REQUIRED_DELIVERY_DATE",
        "DESPATCH_DATE"
    ]

    # Asegurar tipos numéricos
    for col in ["BOX_QUANTITY", "PALLETS_QUANTITY", "PRODUCT_QTY"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df_grouped = (
        df.groupby(group_cols, dropna=False, as_index=False)
        .agg(
            BOX_QUANTITY=("BOX_QUANTITY", "sum"),
            PALLETS_QUANTITY=("PALLETS_QUANTITY", "first"),
            PRODUCT_QTY=("PRODUCT_QTY", "sum"),
            PRODUCT_SKU=("PRODUCT_SKU", "size")
        )
    )

    return df_grouped

# Function to calculate monthly OTIF efficiency metrics to create chart
def calculate_monthly_otif_efficiency(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "CREATION_DATE",
        "OTIF_STATUS",
        "PRODUCT_SKU",
        "PRODUCT_QTY",
        "ORDER_NUMBER",
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["CREATION_DATE"] = pd.to_datetime(
        working_df["CREATION_DATE"],
        errors="coerce"
    )

    working_df["OTIF_STATUS"] = (
        working_df["OTIF_STATUS"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    working_df["PRODUCT_SKU"] = pd.to_numeric(
        working_df["PRODUCT_SKU"],
        errors="coerce"
    ).fillna(0)

    working_df["PRODUCT_QTY"] = pd.to_numeric(
        working_df["PRODUCT_QTY"],
        errors="coerce"
    ).fillna(0)

    working_df = working_df.dropna(subset=["CREATION_DATE"])

    # Solo órdenes que cumplen
    working_df = working_df[working_df["OTIF_STATUS"] == "CUMPLE"]

    if working_df.empty:
        return pd.DataFrame(columns=[
            "MONTH",
            "AVG_LINES_PER_ORDER",
            "AVG_UNITS_PER_ORDER",
            "ORDERS_COUNT"
        ])

    monthly_efficiency = (
        working_df
        .assign(MONTH=working_df["CREATION_DATE"].dt.to_period("M").astype(str))
        .groupby("MONTH", as_index=False)
        .agg(
            AVG_LINES_PER_ORDER=("PRODUCT_SKU", "mean"),
            AVG_UNITS_PER_ORDER=("PRODUCT_QTY", "mean"),
            ORDERS_COUNT=("ORDER_NUMBER", "nunique"),
        )
    )

    monthly_efficiency["AVG_LINES_PER_ORDER"] = monthly_efficiency["AVG_LINES_PER_ORDER"].round(2)
    monthly_efficiency["AVG_UNITS_PER_ORDER"] = monthly_efficiency["AVG_UNITS_PER_ORDER"].round(2)

    return monthly_efficiency

# Function to calculate monthly lead time efficiency metrics to create chart
def calculate_monthly_lead_time_efficiency(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "CREATION_DATE",
        "PACKED_DATE",
        "DESPATCH_DATE",
        "ORDER_STATUS",
        "ORDER_NUMBER"
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    # Convertir fechas
    for col in ["CREATION_DATE", "PACKED_DATE", "DESPATCH_DATE"]:
        working_df[col] = pd.to_datetime(working_df[col], errors="coerce")

    working_df["ORDER_STATUS"] = (
        working_df["ORDER_STATUS"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    # Solo órdenes completadas
    working_df = working_df[working_df["ORDER_STATUS"] == "DESPATCHED"]

    if working_df.empty:
        return pd.DataFrame()

    # Cálculos de tiempos
    working_df["PICKING_DAYS"] = (
        working_df["PACKED_DATE"] - working_df["CREATION_DATE"]
    ).dt.days + 1

    working_df["STAGE_DAYS"] = (
        working_df["DESPATCH_DATE"] - working_df["PACKED_DATE"]
    ).dt.days

    working_df["LEAD_TIME_DAYS"] = (
        working_df["DESPATCH_DATE"] - working_df["CREATION_DATE"]
    ).dt.days + 1

    # Crear mes
    working_df["MONTH"] = working_df["CREATION_DATE"].dt.to_period("M").astype(str)

    # Agrupar por mes
    monthly = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            AVG_PICKING=("PICKING_DAYS", "mean"),
            AVG_STAGE=("STAGE_DAYS", "mean"),
            AVG_LEAD_TIME=("LEAD_TIME_DAYS", "mean"),
            ORDERS=("ORDER_NUMBER", "nunique")
        )
    )

    monthly["AVG_PICKING"] = monthly["AVG_PICKING"].round(2)
    monthly["AVG_STAGE"] = monthly["AVG_STAGE"].round(2)
    monthly["AVG_LEAD_TIME"] = monthly["AVG_LEAD_TIME"].round(2)

    return monthly

# Function to calculate volume metrics (units, orders, skus) by selected period (day, week or month)
def calculate_volume_by_period(
    df: pd.DataFrame,
    date_column: str = "CREATION_DATE",
    period: str = "day"
) -> pd.DataFrame:
    required_columns = [
        date_column,
        "ORDER_NUMBER",
        "PRODUCT_QTY",
        "PRODUCT_SKU",
        "PALLETS_QUANTITY"
    ]

    if df is None or df.empty:
        return pd.DataFrame(columns=["PERIOD", "UNITS", "ORDERS", "SKUS", "PALLETS"])

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df["PRODUCT_QTY"] = pd.to_numeric(working_df["PRODUCT_QTY"], errors="coerce").fillna(0)
    working_df["PRODUCT_SKU"] = pd.to_numeric(working_df["PRODUCT_SKU"], errors="coerce").fillna(0)
    working_df["PALLETS_QUANTITY"] = pd.to_numeric(working_df["PALLETS_QUANTITY"], errors="coerce").fillna(0)

    working_df = working_df.dropna(subset=[date_column])

    if working_df.empty:
        return pd.DataFrame(columns=["PERIOD", "UNITS", "ORDERS", "SKUS", "PALLETS"])

    period = str(period).lower().strip()

    if period == "day":
        working_df["PERIOD"] = working_df[date_column].dt.strftime("%Y-%m-%d")
    elif period == "week":
        iso_calendar = working_df[date_column].dt.isocalendar()
        working_df["PERIOD"] = (
            iso_calendar["year"].astype(str)
            + "-W"
            + iso_calendar["week"].astype(str).str.zfill(2)
        )
    elif period == "month":
        working_df["PERIOD"] = working_df[date_column].dt.to_period("M").astype(str)
    else:
        raise ValueError("period must be 'day', 'week', or 'month'")

    volume_df = (
        working_df
        .groupby("PERIOD", as_index=False)
        .agg(
            UNITS=("PRODUCT_QTY", "sum"),
            ORDERS=("ORDER_NUMBER", "nunique"),
            SKUS=("PRODUCT_SKU", "sum"),
            PALLETS=("PALLETS_QUANTITY", "sum"),
        )
    )

    volume_df["UNITS"] = volume_df["UNITS"].round(0).astype(int)
    volume_df["ORDERS"] = volume_df["ORDERS"].round(0).astype(int)
    volume_df["SKUS"] = volume_df["SKUS"].round(0).astype(int)
    volume_df["PALLETS"] = volume_df["PALLETS"].round(0).astype(int)

    return volume_df

# Function to calculate workload patterns (weekly, weekday and week+weekday)
def calculate_workload_patterns(df: pd.DataFrame, date_column: str = "CREATION_DATE") -> dict:
    required_columns = [date_column, "ORDER_NUMBER", "PRODUCT_QTY", "PRODUCT_SKU"]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df["PRODUCT_QTY"] = pd.to_numeric(working_df["PRODUCT_QTY"], errors="coerce").fillna(0)
    working_df["PRODUCT_SKU"] = pd.to_numeric(working_df["PRODUCT_SKU"], errors="coerce").fillna(0)

    working_df = working_df.dropna(subset=[date_column])

    if working_df.empty:
        empty_df = pd.DataFrame()
        return {
            "weekly_summary": empty_df,
            "weekday_summary": empty_df,
            "week_weekday_summary": empty_df,
            "peak_summary": {}
        }

    iso = working_df[date_column].dt.isocalendar()

    working_df["YEAR"] = iso["year"]
    working_df["WEEK"] = iso["week"]
    working_df["YEAR_WEEK"] = (
        iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)
    )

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

    # Resumen por semana
    weekly_summary = (
        working_df
        .groupby("YEAR_WEEK", as_index=False)
        .agg(
            ORDERS=("ORDER_NUMBER", "nunique"),
            LINES=("PRODUCT_SKU", "sum"),
            UNITS=("PRODUCT_QTY", "sum"),
        )
        .sort_values("YEAR_WEEK")
    )

    # Resumen por día de la semana
    weekday_summary = (
        working_df
        .groupby(["WEEKDAY_NUM", "WEEKDAY"], as_index=False)
        .agg(
            ORDERS=("ORDER_NUMBER", "nunique"),
            LINES=("PRODUCT_SKU", "sum"),
            UNITS=("PRODUCT_QTY", "sum"),
        )
        .sort_values("WEEKDAY_NUM")
        .drop(columns=["WEEKDAY_NUM"])
    )

    # Resumen por semana + día de la semana
    week_weekday_summary = (
        working_df
        .groupby(["YEAR_WEEK", "WEEKDAY_NUM", "WEEKDAY"], as_index=False)
        .agg(
            ORDERS=("ORDER_NUMBER", "nunique"),
            LINES=("PRODUCT_SKU", "sum"),
            UNITS=("PRODUCT_QTY", "sum"),
        )
        .sort_values(["YEAR_WEEK", "WEEKDAY_NUM"])
        .drop(columns=["WEEKDAY_NUM"])
    )

    peak_summary = {}

    if not weekly_summary.empty:
        peak_summary["peak_week_orders"] = weekly_summary.loc[weekly_summary["ORDERS"].idxmax()].to_dict()
        peak_summary["peak_week_lines"] = weekly_summary.loc[weekly_summary["LINES"].idxmax()].to_dict()
        peak_summary["peak_week_units"] = weekly_summary.loc[weekly_summary["UNITS"].idxmax()].to_dict()

    if not weekday_summary.empty:
        peak_summary["peak_weekday_orders"] = weekday_summary.loc[weekday_summary["ORDERS"].idxmax()].to_dict()
        peak_summary["peak_weekday_lines"] = weekday_summary.loc[weekday_summary["LINES"].idxmax()].to_dict()
        peak_summary["peak_weekday_units"] = weekday_summary.loc[weekday_summary["UNITS"].idxmax()].to_dict()

    return {
        "weekly_summary": weekly_summary,
        "weekday_summary": weekday_summary,
        "week_weekday_summary": week_weekday_summary,
        "peak_summary": peak_summary
    }

def calculate_high_complexity_customer_recurrence(
    df: pd.DataFrame,
    client_column: str = "CUSTOMER_GROUP",
    units_column: str = "PRODUCT_QTY",
    lines_column: str = "PRODUCT_SKU",
    order_column: str = "ORDER_NUMBER",
    units_threshold: float | None = None,
    lines_threshold: float | None = None,
    percentile_threshold: float = 0.75
) -> pd.DataFrame:
    """
    Identifica clientes con recurrencia de órdenes de alta complejidad.

    Una orden se considera de alta complejidad si supera el umbral de unidades
    y/o el umbral de líneas. Si no se pasan umbrales explícitos, se calculan
    con percentiles del dataset.

    Retorna un dataframe resumen por cliente.
    """

    required_columns = [client_column, units_column, lines_column, order_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df[client_column] = working_df[client_column].astype("string").str.strip()
    working_df[units_column] = pd.to_numeric(working_df[units_column], errors="coerce").fillna(0)
    working_df[lines_column] = pd.to_numeric(working_df[lines_column], errors="coerce").fillna(0)

    # Si no se pasan umbrales, se calculan con percentiles
    if units_threshold is None:
        units_threshold = working_df[units_column].quantile(percentile_threshold)

    if lines_threshold is None:
        lines_threshold = working_df[lines_column].quantile(percentile_threshold)

    # Regla de alta complejidad
    working_df["HIGH_COMPLEXITY_FLAG"] = (
        (working_df[units_column] >= units_threshold) |
        (working_df[lines_column] >= lines_threshold)
    )

    # Resumen por cliente
    summary_df = (
        working_df
        .groupby(client_column, as_index=False)
        .agg(
            TOTAL_ORDERS=(order_column, "nunique"),
            HIGH_COMPLEXITY_ORDERS=("HIGH_COMPLEXITY_FLAG", "sum"),
            AVG_UNITS_PER_ORDER=(units_column, "mean"),
            AVG_LINES_PER_ORDER=(lines_column, "mean"),
            MAX_UNITS_ORDER=(units_column, "max"),
            MAX_LINES_ORDER=(lines_column, "max"),
        )
    )

    summary_df["AVG_UNITS_PER_ORDER"] = summary_df["AVG_UNITS_PER_ORDER"].round(2)
    summary_df["AVG_LINES_PER_ORDER"] = summary_df["AVG_LINES_PER_ORDER"].round(2)

    summary_df["HIGH_COMPLEXITY_RECURRENCE_PCT"] = 0.0
    valid_mask = summary_df["TOTAL_ORDERS"] > 0
    summary_df.loc[valid_mask, "HIGH_COMPLEXITY_RECURRENCE_PCT"] = (
        summary_df.loc[valid_mask, "HIGH_COMPLEXITY_ORDERS"] /
        summary_df.loc[valid_mask, "TOTAL_ORDERS"] * 100
    ).round(1)

    # Clasificación ejecutiva
    def classify_recurrence(pct: float) -> str:
        if pct >= 50:
            return "Alta recurrencia"
        elif pct >= 25:
            return "Recurrencia media"
        elif pct > 0:
            return "Recurrencia baja"
        return "Sin recurrencia"

    summary_df["RECURRENCE_LEVEL"] = summary_df["HIGH_COMPLEXITY_RECURRENCE_PCT"].apply(classify_recurrence)

    # Ordenar por mayor recurrencia y luego por volumen
    summary_df = summary_df.sort_values(
        by=["HIGH_COMPLEXITY_RECURRENCE_PCT", "HIGH_COMPLEXITY_ORDERS", "TOTAL_ORDERS"],
        ascending=[False, False, False]
    ).reset_index(drop=True)

    return summary_df

def calculate_dispatch_heatmap_patterns(
    df: pd.DataFrame,
    date_column: str = "DESPATCH_DATE"
) -> dict:
    required_columns = [
        date_column,
        "ORDER_NUMBER",
        "PRODUCT_QTY",
        "PRODUCT_SKU",
        "PALLETS_QUANTITY"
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

    working_df = df[required_columns].copy()

    working_df[date_column] = pd.to_datetime(working_df[date_column], errors="coerce")
    working_df["PRODUCT_QTY"] = pd.to_numeric(working_df["PRODUCT_QTY"], errors="coerce").fillna(0)
    working_df["PRODUCT_SKU"] = pd.to_numeric(working_df["PRODUCT_SKU"], errors="coerce").fillna(0)
    working_df["PALLETS_QUANTITY"] = pd.to_numeric(working_df["PALLETS_QUANTITY"], errors="coerce").fillna(0)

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
    working_df["DATE_LABEL"] = working_df[date_column].dt.strftime("%d/%m/%Y")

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

    # Week x Day -> fecha exacta
    week_day_df = (
        working_df
        .groupby(["YEAR_WEEK", "WEEKDAY_NUM", "WEEKDAY"], as_index=False)
        .agg(
            ORDERS=("ORDER_NUMBER", "nunique"),
            LINES=("PRODUCT_SKU", "sum"),
            UNITS=("PRODUCT_QTY", "sum"),
            PALLETS=("PALLETS_QUANTITY", "sum"),
            DATE_FROM=(date_column, "min"),
            DATE_TO=(date_column, "max"),
        )
        .sort_values(["YEAR_WEEK", "WEEKDAY_NUM"])
        .reset_index(drop=True)
    )

    week_day_df["DATE_HOVER"] = week_day_df["DATE_FROM"].dt.strftime("%d/%m/%Y")

    # Month x Day -> rango de fechas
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
            ORDERS=("ORDER_NUMBER", "nunique"),
            LINES=("PRODUCT_SKU", "sum"),
            UNITS=("PRODUCT_QTY", "sum"),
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

def calculate_dispatch_totals(df: pd.DataFrame) -> dict:
    required_columns = [
        "ORDER_NUMBER",
        "PRODUCT_QTY",
        "PRODUCT_SKU",
        "PALLETS_QUANTITY"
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

    working_df = df[required_columns].copy()

    working_df["PRODUCT_QTY"] = pd.to_numeric(working_df["PRODUCT_QTY"], errors="coerce").fillna(0)
    working_df["PRODUCT_SKU"] = pd.to_numeric(working_df["PRODUCT_SKU"], errors="coerce").fillna(0)
    working_df["PALLETS_QUANTITY"] = pd.to_numeric(working_df["PALLETS_QUANTITY"], errors="coerce").fillna(0)

    return {
        "units": int(round(working_df["PRODUCT_QTY"].sum(), 0)),
        "orders": int(working_df["ORDER_NUMBER"].nunique()),
        "lines": int(round(working_df["PRODUCT_SKU"].sum(), 0)),
        "pallets": int(round(working_df["PALLETS_QUANTITY"].sum(), 0))
    }

def calculate_monthly_pallet_complexity(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["CREATION_DATE", "ORDER_NUMBER", "PALLETS_QUANTITY"]

    if df is None or df.empty:
        return pd.DataFrame(columns=["MONTH", "AVG_PALLETS_PER_ORDER", "ORDERS_COUNT"])

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()

    working_df["CREATION_DATE"] = pd.to_datetime(working_df["CREATION_DATE"], errors="coerce")
    working_df["PALLETS_QUANTITY"] = pd.to_numeric(working_df["PALLETS_QUANTITY"], errors="coerce").fillna(0)

    working_df = working_df.dropna(subset=["CREATION_DATE"])

    if working_df.empty:
        return pd.DataFrame(columns=["MONTH", "AVG_PALLETS_PER_ORDER", "ORDERS_COUNT"])

    working_df["MONTH"] = working_df["CREATION_DATE"].dt.month_name()

    month_order = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]

    monthly_df = (
        working_df
        .groupby("MONTH", as_index=False)
        .agg(
            AVG_PALLETS_PER_ORDER=("PALLETS_QUANTITY", "mean"),
            ORDERS_COUNT=("ORDER_NUMBER", "nunique")
        )
    )

    monthly_df["MONTH"] = pd.Categorical(
        monthly_df["MONTH"],
        categories=month_order,
        ordered=True
    )

    monthly_df = monthly_df.sort_values("MONTH")
    monthly_df["AVG_PALLETS_PER_ORDER"] = monthly_df["AVG_PALLETS_PER_ORDER"].round(2)

    return monthly_df

# NEW FUNCTIONS TO OUTBOUND_CLIENT_KPIs.py ===================================================================================================================

# Summary for dispatched orders on time
def calculate_despatched_ontime_summary(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    status_column: str = "ORDER_STATUS_NAME",
    ontime_column: str = "ONTIME",
    cutoff_compliance_column: str = "CUTOFFTIMECOMPLIANCE",
    quantity_column: str = "ITEM_QUANTITY",
    despatched_value: str = "DESPATCHED",
) -> dict:
    """
    Build compliance + volume summary for DESPATCHED orders.
    """
    required_columns = [order_column, status_column, ontime_column]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df[status_column] = (
        working_df[status_column].astype("string").str.upper().str.strip()
    )
    working_df[ontime_column] = (
        working_df[ontime_column].astype("string").str.upper().str.strip()
    )
    if cutoff_compliance_column in working_df.columns:
        working_df[cutoff_compliance_column] = (
            working_df[cutoff_compliance_column].astype("string").str.upper().str.strip()
        )

    despatched_df = working_df[working_df[status_column] == str(despatched_value).upper().strip()]

    total_orders = int(despatched_df[order_column].nunique())
    on_time_orders = int(despatched_df[despatched_df[ontime_column] == "ON TIME"][order_column].nunique())
    late_orders = int(despatched_df[despatched_df[ontime_column] == "LATE"][order_column].nunique())

    on_time_pct = round((on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    late_pct = round((late_orders / total_orders) * 100, 1) if total_orders > 0 else 0

    if cutoff_compliance_column in despatched_df.columns:
        cutoff_on_time_orders = int(
            despatched_df[despatched_df[cutoff_compliance_column] == "ON TIME"][order_column].nunique()
        )
        cutoff_late_orders = int(
            despatched_df[despatched_df[cutoff_compliance_column] == "LATE"][order_column].nunique()
        )
    else:
        cutoff_on_time_orders = 0
        cutoff_late_orders = 0

    cutoff_on_time_pct = (
        round((cutoff_on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    )
    cutoff_late_pct = (
        round((cutoff_late_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    )

    lines_per_order = despatched_df.groupby(order_column).size() if total_orders > 0 else pd.Series(dtype="int64")
    total_lines = int(lines_per_order.sum()) if not lines_per_order.empty else 0
    avg_lines_per_order = round(float(lines_per_order.mean()), 2) if not lines_per_order.empty else 0

    if quantity_column in despatched_df.columns:
        despatched_df[quantity_column] = pd.to_numeric(despatched_df[quantity_column], errors="coerce").fillna(0)
        quantity_per_order = despatched_df.groupby(order_column)[quantity_column].sum()
        total_quantity = int(round(float(quantity_per_order.sum()))) if not quantity_per_order.empty else 0
        avg_quantity_per_order = round(float(quantity_per_order.mean()), 2) if not quantity_per_order.empty else 0
    else:
        total_quantity = 0
        avg_quantity_per_order = 0

    return {
        "total_orders": total_orders,
        "on_time_orders": on_time_orders,
        "late_orders": late_orders,
        "on_time_pct": on_time_pct,
        "late_pct": late_pct,
        "cutoff_on_time_orders": cutoff_on_time_orders,
        "cutoff_late_orders": cutoff_late_orders,
        "cutoff_on_time_pct": cutoff_on_time_pct,
        "cutoff_late_pct": cutoff_late_pct,
        "total_lines": total_lines,
        "avg_lines_per_order": avg_lines_per_order,
        "total_quantity": total_quantity,
        "avg_quantity_per_order": avg_quantity_per_order,
    }


# summary for outbound process times
def calculate_outbound_process_time_summary(
    df: pd.DataFrame,
    status_column: str = "ORDER_STATUS_NAME",
    despatched_value: str = "DESPATCHED",
    start_operation_days_column: str = "TIMECREATIONUNTILPACKED_DAYS",
    start_operation_hours_column: str = "TIMECREATIONUNTILPACKED_HOURS",
    picking_days_column: str = "TOTALTIMEPICKING_DAYS",
    picking_hours_column: str = "TOTALTIMEPICKING_HOURS",
    stage_days_column: str = "TIMESTAGE_DAYS",
    stage_hours_column: str = "TIMESTAGE_HOURS",
    process_days_column: str = "PROCESSCOMPLETE_DAYS",
    process_hours_column: str = "PROCESSCOMPLETE_HOURS",
) -> dict:
    """
    Calculate avg/median for outbound process times on DESPATCHED orders.
    Uses per-order values to avoid double counting multi-line orders.
    """
    required_columns = [status_column, "ORDERNUMBER"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working_df = df.copy()
    working_df[status_column] = (
        working_df[status_column]
        .astype("string")
        .str.upper()
        .str.strip()
    )
    working_df = working_df[working_df[status_column] == str(despatched_value).upper().strip()]

    if working_df.empty:
        return {
            "time_start_operation": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
            "time_picking": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
            "time_stage": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
            "time_process_complete": {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0},
        }

    # Keep one record per order for time metrics.
    per_order_df = (
        working_df
        .sort_values("ORDERNUMBER")
        .drop_duplicates(subset=["ORDERNUMBER"], keep="first")
    )

    def _metric(days_column: str, hours_column: str) -> dict:
        if days_column not in per_order_df.columns or hours_column not in per_order_df.columns:
            return {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0}

        day_values = pd.to_numeric(per_order_df[days_column], errors="coerce")
        hour_values = pd.to_numeric(per_order_df[hours_column], errors="coerce")
        valid = day_values.notna() & hour_values.notna()
        if not valid.any():
            return {"avg_days": 0, "avg_hours": 0, "median_days": 0, "median_hours": 0}

        day_values = day_values[valid]
        hour_values = hour_values[valid]
        return {
            "avg_days": round(float(day_values.mean()), 2),
            "avg_hours": round(float(hour_values.mean()), 2),
            "median_days": round(float(day_values.median()), 2),
            "median_hours": round(float(hour_values.median()), 2),
        }

    return {
        "time_start_operation": _metric(start_operation_days_column, start_operation_hours_column),
        "time_picking": _metric(picking_days_column, picking_hours_column),
        "time_stage": _metric(stage_days_column, stage_hours_column),
        "time_process_complete": _metric(process_days_column, process_hours_column),
    }

# Monthly dispatched orders & On Time % bar chart
def build_monthly_despatched_ontime_bar_chart(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    despatch_date_column: str = "DESPATCHDATE",
    ontime_column: str = "ONTIME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> go.Figure:
    """
    Bar chart of unique DESPATCHED orders per month (by despatch date) with On Time %
    as a line on the secondary axis, linear trend on On Time %, and rich hover on bars.
    """
    if status_column is None:
        if "ORDER_STATUS_NAME" in df.columns:
            status_column = "ORDER_STATUS_NAME"
        elif "ORDERSTATUS" in df.columns:
            status_column = "ORDERSTATUS"
        else:
            fig = go.Figure()
            fig.update_layout(
                title="Órdenes DESPATCHED mensuales y On Time %",
                annotations=[
                    {
                        "text": "Missing status column (ORDER_STATUS_NAME / ORDERSTATUS).",
                        "xref": "paper",
                        "yref": "paper",
                        "x": 0.5,
                        "y": 0.5,
                        "showarrow": False,
                    }
                ],
            )
            return fig

    required = [order_column, status_column, ontime_column, despatch_date_column]
    missing = [c for c in required if c not in df.columns]
    if missing:
        fig = go.Figure()
        fig.update_layout(
            title="ORDERS DISPATCHED & ON-TIME HISTORY",
            annotations=[
                {
                    "text": f"Missing columns: {', '.join(missing)}",
                    "xref": "paper",
                    "yref": "paper",
                    "x": 0.5,
                    "y": 0.5,
                    "showarrow": False,
                }
            ],
        )
        return fig

    working = df.copy()
    working[status_column] = (
        working[status_column].astype("string").str.upper().str.strip()
    )
    despatched = working[working[status_column] == str(despatched_value).upper().strip()].copy()
    despatched["_despatch"] = pd.to_datetime(despatched[despatch_date_column], errors="coerce")
    despatched = despatched.dropna(subset=["_despatch"])
    if despatched.empty:
        fig = go.Figure()
        fig.update_layout(
            title="ORDERS DISPATCHED & ON-TIME HISTORY",
            annotations=[
                {
                    "text": "There are no DESPATCHED orders with a valid despatch date.",
                    "xref": "paper",
                    "yref": "paper",
                    "x": 0.5,
                    "y": 0.5,
                    "showarrow": False,
                }
            ],
        )
        return fig

    despatched[ontime_column] = (
        despatched[ontime_column].astype("string").str.upper().str.strip()
    )
    despatched = despatched.sort_values("_despatch")
    per_order = despatched.drop_duplicates(subset=[order_column], keep="first")
    per_order["period"] = per_order["_despatch"].dt.to_period("M")

    rows: list[dict] = []
    for period in sorted(per_order["period"].dropna().unique()):
        sub = per_order[per_order["period"] == period]
        total_orders = int(sub[order_column].nunique())
        on_time_orders = int(sub[sub[ontime_column] == "ON TIME"][order_column].nunique())
        late_orders = int(sub[sub[ontime_column] == "LATE"][order_column].nunique())
        on_time_pct = round((on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0.0
        label = period.to_timestamp().strftime("%b %Y")
        rows.append(
            {
                "period": period,
                "label": label,
                "total_orders": total_orders,
                "on_time_orders": on_time_orders,
                "late_orders": late_orders,
                "on_time_pct": on_time_pct,
            }
        )

    monthly_df = pd.DataFrame(rows)
    if monthly_df.empty:
        fig = go.Figure()
        fig.update_layout(title="ORDERS DISPATCHED & ON-TIME HISTORY")
        return fig

    n = len(monthly_df)
    x_labels = monthly_df["label"].tolist()
    totals = monthly_df["total_orders"].astype(int).values
    on_times = monthly_df["on_time_orders"].astype(int).values
    lates = monthly_df["late_orders"].astype(int).values
    pcts = monthly_df["on_time_pct"].astype(float).values

    if n >= 2:
        x_idx = np.arange(n, dtype=float)
        trend = np.polyval(np.polyfit(x_idx, pcts, 1), x_idx)
    else:
        trend = pcts.astype(float)

    customdata = np.column_stack([totals, on_times, lates, pcts, trend])

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    bar_text = [str(int(t)) for t in totals]
    pct_text = [f"{float(p):.1f}%" for p in pcts]

    fig.add_trace(
        go.Bar(
            x=x_labels,
            y=totals,
            name="ORDERS DISPATCHED",
            marker_color="#FDD402",
            text=bar_text,
            textposition="outside",
            textfont={"size": 12, "color": "#FDD402"},
            customdata=customdata,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Total orders: %{customdata[0]}<br>"
                "On time: %{customdata[1]}<br>"
                "Late: %{customdata[2]}<br>"
                "On time %: %{customdata[3]}%<br>"
                "On time trend: %{customdata[4]:.1f}%"
                "<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Scatter(
            x=x_labels,
            y=pcts,
            name="On Time %",
            mode="lines+markers+text",
            line={"color": "#A9FD02", "width": 3},
            marker={"size": 8},
            text=pct_text,
            textposition="top center",
            textfont={"size": 12, "color": "#A9FD02"},
            hovertemplate="<b>%{x}</b><br>On Time %: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.add_trace(
        go.Scatter(
            x=x_labels,
            y=trend,
            name="On Time % Trend",
            mode="lines",
            line={"color": "#FFFFFF", "width": 2, "dash": "dash"},
            hovertemplate="<b>%{x}</b><br>On Time % Trend: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(
        title="ORDERS DISPATCHED & ON-TIME HISTORY",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hovermode="x unified",
        margin={"l": 48, "r": 48, "t": 80, "b": 48},
        bargap=0.2,
    )
    fig.update_yaxes(title_text="Quantity of orders", secondary_y=False)
    fig.update_yaxes(title_text="On Time %", range=[0, 105], secondary_y=True)

    return fig

# Volume trend charts
def build_outbound_volume_trend_charts(
    df: pd.DataFrame,
    period_group: str = "Month",
    order_column: str = "ORDERNUMBER",
    date_column: str = "DESPATCHDATE",
    quantity_column: str = "ITEM_QUANTITY",
    ontime_column: str = "ONTIME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> dict[str, go.Figure]:
    """
    Build independent volume charts for Units, Orders and Lines grouped by Month/Week/Day.
    Highlights the period with the maximum volume in red.
    """
    filtered_or_error = _get_despatched_compliant_orders(
        df=df,
        order_column=order_column,
        despatch_date_column=date_column,
        ontime_column=ontime_column,
        status_column=status_column,
        despatched_value=despatched_value,
    )
    if isinstance(filtered_or_error, str):
        message = filtered_or_error
        return {
            "units": _empty_chart("UNITS VOLUME", message),
            "orders": _empty_chart("ORDERS VOLUME", message),
            "lines": _empty_chart("LINES VOLUME", message),
        }
    working_df = filtered_or_error.copy()

    working_df["_date"] = pd.to_datetime(working_df[date_column], errors="coerce")

    group_value = str(period_group).strip().lower()
    if group_value == "day":
        working_df["_period"] = working_df["_date"].dt.to_period("D")
        working_df["_label"] = working_df["_period"].dt.strftime("%Y-%m-%d")
    elif group_value == "week":
        week_start = working_df["_date"] - pd.to_timedelta(working_df["_date"].dt.weekday, unit="D")
        working_df["_period"] = week_start.dt.to_period("W-MON")
        working_df["_label"] = week_start.dt.strftime("W%V %Y")
    else:
        working_df["_period"] = working_df["_date"].dt.to_period("M")
        working_df["_label"] = working_df["_period"].dt.strftime("%b %Y")

    if quantity_column in working_df.columns:
        working_df["_qty"] = pd.to_numeric(working_df[quantity_column], errors="coerce").fillna(0)
    else:
        working_df["_qty"] = 0

    grouped = (
        working_df
        .groupby(["_period", "_label"], as_index=False)
        .agg(
            units=("_qty", "sum"),
            orders=(order_column, "nunique"),
            lines=(order_column, "size"),
        )
        .sort_values("_period")
        .reset_index(drop=True)
    )

    charts = {
        "units": _build_single_volume_chart(
            grouped,
            metric_column="units",
            title="UNITS VOLUME",
            y_axis_title="Units",
            bar_color="#FDD402",
        ),
        "orders": _build_single_volume_chart(
            grouped,
            metric_column="orders",
            title="ORDERS VOLUME",
            y_axis_title="Orders",
            bar_color="#FDD402",
        ),
        "lines": _build_single_volume_chart(
            grouped,
            metric_column="lines",
            title="LINES VOLUME",
            y_axis_title="Lines",
            bar_color="#FDD402",
        ),
    }
    return charts


def _empty_chart(title: str, message: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        title=title,
        annotations=[
            {
                "text": message,
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
            }
        ],
    )
    return fig

# Single volume chart
def _build_single_volume_chart(
    grouped_df: pd.DataFrame,
    metric_column: str,
    title: str,
    y_axis_title: str,
    bar_color: str,
) -> go.Figure:
    if grouped_df.empty:
        return _empty_chart(title, "No data available.")

    chart_df = grouped_df.copy()
    chart_df[metric_column] = pd.to_numeric(chart_df[metric_column], errors="coerce").fillna(0)

    x_labels = chart_df["_label"].tolist()
    y_values = chart_df[metric_column].astype(float).values
    n_points = len(y_values)

    max_value = float(np.max(y_values)) if n_points > 0 else 0
    bar_colors = ["#EF4444" if value == max_value and max_value > 0 else bar_color for value in y_values]
    bar_text = [f"{int(v)}" if float(v).is_integer() else f"{v:.2f}" for v in y_values]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=x_labels,
            y=y_values,
            name=y_axis_title,
            marker_color=bar_colors,
            text=bar_text,
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Volume: %{y}<extra></extra>",
        )
    )

    fig.update_layout(
        title=title,
        hovermode="x unified",
        margin={"l": 40, "r": 20, "t": 56, "b": 40},
        showlegend=False,
    )
    fig.update_yaxes(title_text=y_axis_title)
    return fig


def build_outbound_weekday_charts(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    order_date_column: str = "ORDERDATE",
    despatch_date_column: str = "DESPATCHDATE",
    ontime_column: str = "ONTIME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> dict[str, go.Figure]:
    """
    Build two charts:
    - Day of week with most created orders (ORDERDATE)
    - Day of week with most despatched orders (DESPATCHDATE)
    Using only DESPATCHED orders with valid DESPATCHDATE and ONTIME in ON TIME/LATE.
    """
    filtered_or_error = _get_despatched_compliant_orders(
        df=df,
        order_column=order_column,
        despatch_date_column=despatch_date_column,
        ontime_column=ontime_column,
        status_column=status_column,
        despatched_value=despatched_value,
    )
    if isinstance(filtered_or_error, str):
        message = filtered_or_error
        return {
            "created_by_weekday": _empty_chart("ORDERS CREATED BY WEEKDAY", message),
            "despatched_by_weekday": _empty_chart("ORDERS DESPATCHED BY WEEKDAY", message),
        }
    working_df = filtered_or_error.copy()

    weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    working_df["_despatch_dt"] = pd.to_datetime(working_df[despatch_date_column], errors="coerce")
    working_df["_order_dt"] = pd.to_datetime(working_df[order_date_column], errors="coerce") if order_date_column in working_df.columns else pd.NaT

    created_fig = _build_weekday_chart(
        frame=working_df,
        date_col="_order_dt",
        order_column=order_column,
        title="ORDERS CREATED BY WEEKDAY",
        weekdays=weekdays,
        color="#FDD402",
    )
    despatched_fig = _build_weekday_chart(
        frame=working_df,
        date_col="_despatch_dt",
        order_column=order_column,
        title="ORDERS DESPATCHED BY WEEKDAY",
        weekdays=weekdays,
        color="#FDD402",
    )
    return {
        "created_by_weekday": created_fig,
        "despatched_by_weekday": despatched_fig,
    }

# Top 10 clients by orders, including items as a secondary metric.
# Client is read from FIRSTNAME.
def build_top10_clients_orders_items_chart(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    client_column: str = "FIRSTNAME",
    despatch_date_column: str = "DESPATCHDATE",
    quantity_column: str = "ITEM_QUANTITY",
    ontime_column: str = "ONTIME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> go.Figure:
    """
    Top 10 clients by orders, including items as a secondary metric.
    Client is read from FIRSTNAME.
    """
    return _build_top10_entity_orders_items_chart(
        df=df,
        title="TOP 10 CLIENTS BY ORDERS & ITEMS",
        entity_column=client_column,
        entity_label="Client",
        order_column=order_column,
        despatch_date_column=despatch_date_column,
        quantity_column=quantity_column,
        ontime_column=ontime_column,
        status_column=status_column,
        despatched_value=despatched_value,
    )


def build_top10_pos_orders_items_chart(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    pos_column: str = "COMPANYNAME",
    despatch_date_column: str = "DESPATCHDATE",
    quantity_column: str = "ITEM_QUANTITY",
    ontime_column: str = "ONTIME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> go.Figure:
    """
    Top 10 points of sale by orders, including items as a secondary metric.
    Point of sale is read from COMPANYNAME.
    """
    return _build_top10_entity_orders_items_chart(
        df=df,
        title="TOP 10 POINTS OF SALE BY ORDERS & ITEMS",
        entity_column=pos_column,
        entity_label="Point of sale",
        order_column=order_column,
        despatch_date_column=despatch_date_column,
        quantity_column=quantity_column,
        ontime_column=ontime_column,
        status_column=status_column,
        despatched_value=despatched_value,
    )


# Corporate yellow scale: darkest (largest share) → lightest (smallest share).
_PIE_CHANNEL_COLORS_DESC = [
    "#191500",  # 950
    "#473B01",  # 900
    "#746101",  # 800
    "#A28702",  # 700
    "#CFAD02",  # 600
    "#FDD402",  # 500
    "#FDDB30",  # 400
    "#FDE35D",  # 300
    "#FEEB8B",  # 200
    "#FEF3B8",  # 100
    "#FFFBE6",  # 50
]


def _pie_colors_by_rank_descending(n_slices: int) -> list[str]:
    """Map slice index 0 (largest %) → darkest tone; spread across palette if many slices."""
    if n_slices <= 0:
        return []
    last = len(_PIE_CHANNEL_COLORS_DESC) - 1
    if n_slices == 1:
        return [_PIE_CHANNEL_COLORS_DESC[0]]
    return [
        _PIE_CHANNEL_COLORS_DESC[round(i * last / (n_slices - 1))]
        for i in range(n_slices)
    ]


def build_despatched_channel_share_pie(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    channel_column: str = "CHANNEL_NAME",
    status_column: str | None = None,
    despatched_value: str = "DESPATCHED",
) -> go.Figure:
    """
    Pie chart: share of unique DESPATCHED orders by channel name.
    Slice labels show channel and percent; hover shows order counts.
    """
    title = "DESPATCHED ORDERS BY CHANNEL"
    working_df = df.copy()

    resolved_status = status_column
    if resolved_status is None:
        if "ORDER_STATUS_NAME" in working_df.columns:
            resolved_status = "ORDER_STATUS_NAME"
        elif "ORDERSTATUS" in working_df.columns:
            resolved_status = "ORDERSTATUS"

    if not resolved_status or resolved_status not in working_df.columns:
        return _empty_chart(title, "Missing status column (ORDER_STATUS_NAME / ORDERSTATUS).")
    if channel_column not in working_df.columns:
        return _empty_chart(title, f"Missing column: {channel_column}.")

    working_df[resolved_status] = (
        working_df[resolved_status].astype("string").str.upper().str.strip()
    )
    working_df = working_df[
        working_df[resolved_status] == str(despatched_value).upper().strip()
    ]
    if working_df.empty:
        return _empty_chart(title, "No DESPATCHED orders for the current filters.")

    dedup = working_df.drop_duplicates(subset=[order_column])
    channel_series = (
        dedup[channel_column]
        .astype("string")
        .fillna("")
        .str.strip()
        .replace("", "Unknown")
    )
    counts = channel_series.value_counts()
    if counts.empty:
        return _empty_chart(title, "No channel data.")

    # Largest share first → darkest color; smallest share → lightest.
    counts = counts.sort_values(ascending=False)
    labels = counts.index.astype(str).tolist()
    values = counts.values.astype(int)
    slice_colors = _pie_colors_by_rank_descending(len(labels))

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                sort=False,
                direction="clockwise",
                textinfo="label+percent",
                textposition="outside",
                textfont={"size": 11, "color": "#E2E8F0"},
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Orders: %{value}<br>"
                    "Share: %{percent}<extra></extra>"
                ),
                marker={
                    "colors": slice_colors,
                    "line": {"color": "#0f172a", "width": 1},
                },
            )
        ]
    )
    fig.update_layout(
        title=title,
        showlegend=True,
        legend={"orientation": "v", "yanchor": "middle", "y": 0.5},
        margin={"t": 60, "b": 60, "l": 40, "r": 40},
    )
    return fig


def _get_despatched_compliant_orders(
    df: pd.DataFrame,
    order_column: str,
    despatch_date_column: str,
    ontime_column: str,
    status_column: str | None,
    despatched_value: str,
) -> pd.DataFrame | str:
    working_df = df.copy()

    resolved_status_column = status_column
    if resolved_status_column is None:
        if "ORDER_STATUS_NAME" in working_df.columns:
            resolved_status_column = "ORDER_STATUS_NAME"
        elif "ORDERSTATUS" in working_df.columns:
            resolved_status_column = "ORDERSTATUS"

    required_columns = [order_column, despatch_date_column, ontime_column]
    if resolved_status_column:
        required_columns.append(resolved_status_column)
    missing_columns = [col for col in required_columns if col not in working_df.columns]
    if missing_columns:
        return f"Missing required columns: {', '.join(missing_columns)}"

    if resolved_status_column:
        working_df[resolved_status_column] = (
            working_df[resolved_status_column].astype("string").str.upper().str.strip()
        )
        working_df = working_df[
            working_df[resolved_status_column] == str(despatched_value).upper().strip()
        ]

    working_df[ontime_column] = working_df[ontime_column].astype("string").str.upper().str.strip()
    working_df = working_df[working_df[ontime_column].isin(["ON TIME", "LATE"])]

    working_df["_despatch_filter_date"] = pd.to_datetime(working_df[despatch_date_column], errors="coerce")
    working_df = working_df.dropna(subset=["_despatch_filter_date"])

    if working_df.empty:
        return "No DESPATCHED records with valid DESPATCHDATE and ONTIME in ON TIME/LATE."
    return working_df


def _build_weekday_chart(
    frame: pd.DataFrame,
    date_col: str,
    order_column: str,
    title: str,
    weekdays: list[str],
    color: str,
) -> go.Figure:
    valid = frame.dropna(subset=[date_col]).copy()
    if valid.empty:
        return _empty_chart(title, "No valid date records for this chart.")

    valid["_weekday"] = valid[date_col].dt.day_name()
    grouped = (
        valid
        .groupby("_weekday", as_index=False)[order_column]
        .nunique()
        .rename(columns={order_column: "orders"})
    )
    grouped["_weekday"] = pd.Categorical(grouped["_weekday"], categories=weekdays, ordered=True)
    grouped = grouped.sort_values("_weekday")

    y_values = grouped["orders"].astype(float).values
    max_value = float(np.max(y_values)) if len(y_values) > 0 else 0
    bar_colors = ["#EF4444" if value == max_value and max_value > 0 else color for value in y_values]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=grouped["_weekday"].astype(str).tolist(),
            y=y_values,
            marker_color=bar_colors,
            text=[str(int(v)) for v in y_values],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Orders: %{y}<extra></extra>",
        )
    )
    fig.update_layout(
        title=title,
        showlegend=False,
        margin={"l": 40, "r": 20, "t": 56, "b": 40},
    )
    fig.update_yaxes(title_text="Orders")
    return fig


def _build_top10_entity_orders_items_chart(
    df: pd.DataFrame,
    title: str,
    entity_column: str,
    entity_label: str,
    order_column: str,
    despatch_date_column: str,
    quantity_column: str,
    ontime_column: str,
    status_column: str | None,
    despatched_value: str,
) -> go.Figure:
    filtered_or_error = _get_despatched_compliant_orders(
        df=df,
        order_column=order_column,
        despatch_date_column=despatch_date_column,
        ontime_column=ontime_column,
        status_column=status_column,
        despatched_value=despatched_value,
    )
    if isinstance(filtered_or_error, str):
        return _empty_chart(title, filtered_or_error)
    working_df = filtered_or_error.copy()

    if entity_column not in working_df.columns:
        return _empty_chart(title, f"Missing required column: {entity_column}")

    if quantity_column in working_df.columns:
        working_df["_qty"] = pd.to_numeric(working_df[quantity_column], errors="coerce").fillna(0)
    else:
        working_df["_qty"] = 0

    working_df["_entity"] = (
        working_df[entity_column]
        .astype("string")
        .fillna("")
        .str.strip()
    )
    # Exclude blank/unknown values to keep only valid entities in Top 10.
    invalid_entity_mask = (
        working_df["_entity"].eq("")
        | working_df["_entity"].str.upper().isin(["UNKNOWN", "UNK", "N/A", "NA", "NONE", "NULL"])
    )
    working_df = working_df[~invalid_entity_mask]

    grouped = (
        working_df
        .groupby("_entity", as_index=False)
        .agg(
            orders=(order_column, "nunique"),
            items=("_qty", "sum"),
        )
        .sort_values(["orders", "items"], ascending=False)
        .head(10)
    )
    if grouped.empty:
        return _empty_chart(title, "No valid records found (blank/unknown entities were excluded).")

    grouped = grouped.sort_values(["orders", "items"], ascending=[False, False]).reset_index(drop=True)
    max_orders = grouped["orders"].max()
    bar_colors = ["#EF4444" if orders == max_orders and max_orders > 0 else "#FDD402" for orders in grouped["orders"]]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=grouped["_entity"].tolist(),
            y=grouped["orders"].astype(float).values,
            name="Orders",
            marker_color=bar_colors,
            text=grouped["orders"].astype(int).astype(str).tolist(),
            textposition="inside",
            insidetextanchor="start",
            hovertemplate=f"<b>%{{x}}</b><br>{entity_label} orders: %{{y}}<extra></extra>",
            yaxis="y1",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=grouped["_entity"].tolist(),
            y=grouped["items"].astype(float).values,
            name="Items",
            mode="lines+text",
            text=[f"{int(v)}" if float(v).is_integer() else f"{v:.2f}" for v in grouped["items"].astype(float).values],
            texttemplate="<span style='background-color:#FFFFFF;color:#746101'>%{text}</span>",
            textposition="top center",
            line={"color": "#746101", "width": 2},
            textfont={"size": 11, "color": "#746101"},
            hovertemplate=f"<b>%{{x}}</b><br>{entity_label} items: %{{y}}<extra></extra>",
            yaxis="y2",
        )
    )

    fig.update_layout(
        title=title,
        margin={"l": 40, "r": 50, "t": 60, "b": 80},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        xaxis={"title": entity_label, "tickangle": -25},
        yaxis={"title": "Orders", "side": "left", "showgrid": True},
        yaxis2={"title": "Items", "overlaying": "y", "side": "right", "showgrid": False},
    )
    return fig
