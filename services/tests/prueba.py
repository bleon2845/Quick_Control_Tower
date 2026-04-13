
# ANALYSIS.PY =============================================================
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

def calculate_days_stage(df: pd.DataFrame, status_list: list = None) -> dict:

    if "DAYS_STAGE" not in df.columns:
        raise ValueError("Column DAYS_STAGE not found")

    working_df = df.copy()

    # Normalize ORDER_STATUS to uppercase and strip whitespace for consistent filtering
    working_df["ORDER_STATUS"] = (
        working_df["ORDER_STATUS"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    # Filter by status if status_list is provided
    if status_list is not None:
        status_list = [s.upper().strip() for s in status_list]
        working_df = working_df[working_df["ORDER_STATUS"].isin(status_list)]

    # Convert DAYS_STAGE to numeric, coercing errors to NaN, and drop rows with NaN values
    series = pd.to_numeric(working_df["DAYS_STAGE"], errors="coerce").dropna()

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

def calculate_outbound_variability(df: pd.DataFrame) -> dict:

    df = df.copy()

    df["DESPATCH_DATE"] = pd.to_datetime(df["DESPATCH_DATE"], errors="coerce")
    df["PRODUCT_QTY"] = pd.to_numeric(df["PRODUCT_QTY"], errors="coerce")

    df = df.dropna(subset=["DESPATCH_DATE", "PRODUCT_QTY"])

    # Agrupación diaria
    df_daily = (
        df.groupby(df["DESPATCH_DATE"].dt.date)["PRODUCT_QTY"]
        .sum()
    )

    if len(df_daily) == 0:
        return {
            "variability": 0,
            "max_day": 0,
            "min_day": 0,
            "average_units": 0,
            "variability_index": 0
        }

    max_day = df_daily.max()
    min_day = df_daily.min()
    average_units = df_daily.mean()

    variability = max_day - min_day

    # Evitar división por cero
    variability_index = 0
    if average_units > 0:
        variability_index = (max_day / average_units) * 100

    return {
        "variability": round(variability),
        "max_day": int(max_day),
        "min_day": int(min_day),
        "average_units": round(average_units),
        "variability_index": round(variability_index, 2)
    }

def calculate_order_density(df: pd.DataFrame) -> dict:
    required_columns = ["ORDER_NUMBER", "PRODUCT_QTY"]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    working_df = df.copy()
    working_df["PRODUCT_QTY"] = pd.to_numeric(working_df["PRODUCT_QTY"], errors="coerce")
    working_df = working_df.dropna(subset=["ORDER_NUMBER", "PRODUCT_QTY"])

    total_units = working_df["PRODUCT_QTY"].sum()
    total_orders = working_df["ORDER_NUMBER"].nunique()

    average_units_per_order = 0
    if total_orders > 0:
        average_units_per_order = round(total_units / total_orders, 2)

    return {
        "average_units_per_order": average_units_per_order,
        "total_units": int(total_units),
        "total_orders": int(total_orders)
    }

def calculate_monthly_avg_days_packed(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = ["PACKED_DATE", "DAYS_PACKED"]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    working_df = df.copy()

    working_df["PACKED_DATE"] = pd.to_datetime(working_df["PACKED_DATE"], errors="coerce")
    working_df["DAYS_PACKED"] = pd.to_numeric(working_df["DAYS_PACKED"], errors="coerce")

    working_df = working_df.dropna(subset=["PACKED_DATE", "DAYS_PACKED"])

    if working_df.empty:
        return pd.DataFrame(columns=["MONTH", "AVG_DAYS_PACKED"])

    monthly_avg = (
        working_df
        .assign(MONTH=working_df["PACKED_DATE"].dt.to_period("M").astype(str))
        .groupby("MONTH", as_index=False)["DAYS_PACKED"]
        .mean()
        .rename(columns={"DAYS_PACKED": "AVG_DAYS_PACKED"})
    )

    monthly_avg["AVG_DAYS_PACKED"] = monthly_avg["AVG_DAYS_PACKED"].round(2)

    return monthly_avg




# UI.PY =============================================================

def process_days_card(average_days, median_days):

    if average_days <= 6:
        badge = "Sobre SLA"
        color = "#22c55e"
    elif average_days <= 7:
        badge = "Aceptable"
        color = "#f59e0b"
    else:
        badge = "Crítico"
        color = "#ef4444"

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">CYCLE TIME</div>
        <div class="qct-kpi-value">{average_days}</div>
        <div class="qct-kpi-sub">% días promedio Creación -> Despacho</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Mediana: {median_days} días</div>
        <div style="margin-top:10px;display:inline-block;padding:6px 12px;border-radius:20px;background:{color}22;color:{color};font-size:12px;font-weight:600;">
            ✓ {badge}
        </div>
    </div>
    """

    st.markdown(html, unsafe_allow_html=True)

def takt_time_card(takt_time, available_days, total_orders):

    if takt_time <= 6:
        badge = "Sobre SLA"
        color = "#22c55e"
    elif takt_time <= 7:
        badge = "Aceptable"
        color = "#f59e0b"
    else:
        badge = "Crítico"
        color = "#ef4444"

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">TAKT TIME</div>
        <div class="qct-kpi-value">{takt_time}</div>
        <div class="qct-kpi-sub">días por orden</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub"> {available_days} días disponibles/ {total_orders} órdenes</div>
        <div style="margin-top:10px;display:inline-block;padding:6px 12px;border-radius:20px;background:{color}22;color:{color};font-size:12px;font-weight:600;">
            ✓ {badge}
        </div>
    </div>
    """

    st.markdown(html, unsafe_allow_html=True)

def ratio_ct_card(ct_tt_ratio):

    if ct_tt_ratio <= 1:
        badge = "Flujo Eficiente"
        color = "#22c55e"
    elif ct_tt_ratio <= 1.5:
        badge = "Riesgo Cuello de Botella"
        color = "#f59e0b"
    else:
        badge = "Cuello de Botella"
        color = "#ef4444"

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">RATIO CT / TT</div>
        <div class="qct-kpi-value">{ct_tt_ratio}</div>
        <div class="qct-kpi-sub">eficiencia de flujo</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">CT supera TT / Cuello de Botella</div>
        <div style="margin-top:10px;display:inline-block;padding:6px 12px;border-radius:20px;background:{color}22;color:{color};font-size:12px;font-weight:600;">
            ✓ {badge}
        </div>
    </div>
    """

    st.markdown(html, unsafe_allow_html=True)



def gap_staging_card(stage_avg, subtitle="Entre Picked y Despatch"):

    try:
        stage_avg = float(stage_avg)
    except (TypeError, ValueError):
        stage_avg = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">GAP STAGING</div>
        <div class="qct-kpi-value">{stage_avg} d</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Tiempo promedio de staging</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def units_wip(units, subtitle="Total Unidades Sin Despachar"):

    try:
        units = float(units)
    except (TypeError, ValueError):
        units = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">WIP CONGELADO</div>
        <div class="qct-kpi-value">{units} uds</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Unidades In Progress sin despachar</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def units_variability_outbound(units, subtitle="Pico vs Mínimo Diario", max_day=0, min_day=0):

    try:
        units = float(units)
    except (TypeError, ValueError):
        units = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">OUTBOUND DIARIO</div>
        <div class="qct-kpi-value">{units} uds</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Pico {max_day} vs Mínimo Diario {min_day}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def units_stage_picked(average_days_stage, subtitle="Dias Stock Inmovilizado"):

    try:
        average_days_stage = float(average_days_stage)
    except (TypeError, ValueError):
        average_days_stage = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">DIAS WIP</div>
        <div class="qct-kpi-value">{average_days_stage} d</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Unidades In Progress sin despachar</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def units_variability_index(variability_index, subtitle="Pico vs Promedio", max_day=0, average_units=0):

    try:
        variability_index = float(variability_index)
    except (TypeError, ValueError):
        variability_index = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">ÍNDICE VARIABILIDAD</div>
        <div class="qct-kpi-value">{variability_index}%</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Pico {max_day} vs Promedio {average_units}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def density_order_card(average_units_per_order, subtitle="Unidades / Orden"):

    try:
        average_units_per_order = float(average_units_per_order)
    except (TypeError, ValueError):
        average_units_per_order = 0

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">DENSIDAD DE ORDEN</div>
        <div class="qct-kpi-value">{average_units_per_order}</div>
        <div class="qct-kpi-sub">{subtitle}</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">Promedio de unidades por orden</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def fill_rate_card(fill_rate, dispatched_orders, total_orders):

    if fill_rate >= 95:
        badge = "Alta tasa"
        color = "#22c55e"
    elif fill_rate >= 85:
        badge = "Aceptable"
        color = "#f59e0b"
    else:
        badge = "Crítico"
        color = "#ef4444"

    html = f"""
    <div class="qct-kpi-card">
        <div class="qct-kpi-title">FILL RATE</div>
        <div class="qct-kpi-value">{fill_rate}%</div>
        <div class="qct-kpi-sub">% órdenes despachadas</div>
        <div style="height:1px;background:#333;margin:12px 0;"></div>
        <div class="qct-kpi-sub">{dispatched_orders} despachadas de {total_orders} órdenes</div>
        <div style="margin-top:10px;display:inline-block;padding:6px 12px;border-radius:20px;background:{color}22;color:{color};font-size:12px;font-weight:600;">
            ✓ {badge}
        </div>
    </div>
    """

    st.markdown(html, unsafe_allow_html=True)

