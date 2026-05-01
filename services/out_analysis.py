import pandas as pd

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

    despatched_df = working_df[working_df[status_column] == str(despatched_value).upper().strip()]

    total_orders = int(despatched_df[order_column].nunique())
    on_time_orders = int(despatched_df[despatched_df[ontime_column] == "ON TIME"][order_column].nunique())
    late_orders = int(despatched_df[despatched_df[ontime_column] == "LATE"][order_column].nunique())

    on_time_pct = round((on_time_orders / total_orders) * 100, 1) if total_orders > 0 else 0
    late_pct = round((late_orders / total_orders) * 100, 1) if total_orders > 0 else 0

    lines_per_order = despatched_df.groupby(order_column).size() if total_orders > 0 else pd.Series(dtype="int64")
    total_lines = int(lines_per_order.sum()) if not lines_per_order.empty else 0
    avg_lines_per_order = round(float(lines_per_order.mean()), 2) if not lines_per_order.empty else 0

    if quantity_column in despatched_df.columns:
        despatched_df[quantity_column] = pd.to_numeric(despatched_df[quantity_column], errors="coerce").fillna(0)
        quantity_per_order = despatched_df.groupby(order_column)[quantity_column].sum()
        total_quantity = round(float(quantity_per_order.sum()), 2) if not quantity_per_order.empty else 0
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
