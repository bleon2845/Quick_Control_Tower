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

    # Columnas para agrupar (dimensiones)
    group_cols = [
        "ORDER_NUMBER",
        "COMPANY_NAME",
        "ORDER_STATUS",
        "CREATION_DATE",
        "PACKED_DATE",
        "REQUIRED_DELIVERY_DATE",
        "DESPATCH_DATE"
    ]

    # Columnas a sumar (métricas)
    sum_cols = [
        "BOX_QUANTITY",
        "PALLETS_QUANTITY",
        "PRODUCT_QTY"
    ]

    # Agrupación principal
    df_grouped = (
        df.groupby(group_cols, dropna=False)[sum_cols]
        .sum()
        .reset_index()
    )

    # PRODUCT_SKU → conteo de SKUs únicos por orden
    sku_count = (
        df.groupby(group_cols, dropna=False)
        .size()
        .reset_index(name="PRODUCT_SKU")
    )

    # Merge para mantener el nombre PRODUCT_SKU
    df_grouped = df_grouped.merge(
        sku_count,
        on=group_cols,
        how="left"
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