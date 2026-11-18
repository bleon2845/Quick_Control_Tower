"""Outbound KPI analytics (summaries, late tables, chart data helpers)."""

from __future__ import annotations

import pandas as pd

from services.kpi_in_full import in_full_order_key, normalize_in_full_order_number

# Summary for dispatched orders on time
def calculate_despatched_ontime_summary(
    df: pd.DataFrame,
    order_column: str = "ORDERNUMBER",
    status_column: str = "ORDER_STATUS_NAME",
    ontime_column: str = "ONTIME",
    cutoff_compliance_column: str = "CUTOFFTIMECOMPLIANCE",
    quantity_column: str = "ITEM_QUANTITY",
    despatched_value: str = "DESPATCHED",
    in_full_keys: set[tuple[str, str]] | None = None,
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

    in_full_issue_orders = count_in_full_orders(
        despatched_df,
        in_full_keys=in_full_keys,
        order_column=order_column,
    )
    in_full_orders = max(total_orders - in_full_issue_orders, 0)
    in_full_pct = round((in_full_orders / total_orders) * 100, 1) if total_orders > 0 else 0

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
        "in_full_issue_orders": in_full_issue_orders,
        "in_full_orders": in_full_orders,
        "in_full_pct": in_full_pct,
        "total_lines": total_lines,
        "avg_lines_per_order": avg_lines_per_order,
        "total_quantity": total_quantity,
        "avg_quantity_per_order": avg_quantity_per_order,
    }


def despatched_order_pair_series(
    df: pd.DataFrame,
    *,
    order_column: str = "ORDERNUMBER",
) -> pd.Series:
    """(CLIENTSHORTNAME, normalized ORDERNUMBER) aligned to ``df`` index."""
    if df is None or df.empty:
        return pd.Series(dtype="object")
    order_values = df[order_column].map(normalize_in_full_order_number)
    if "CLIENTSHORTNAME" in df.columns:
        customer_values = df["CLIENTSHORTNAME"].astype("string").fillna("").str.upper().str.strip()
    else:
        customer_values = pd.Series([""] * len(df), index=df.index)
    return pd.Series(
        [
            in_full_order_key(customer, order)
            for customer, order in zip(customer_values.tolist(), order_values.tolist())
        ],
        index=df.index,
    )


def count_in_full_orders(
    df: pd.DataFrame,
    *,
    in_full_keys: set[tuple[str, str]] | None,
    order_column: str = "ORDERNUMBER",
) -> int:
    if df is None or df.empty or not in_full_keys or order_column not in df.columns:
        return 0
    pair_keys = despatched_order_pair_series(df, order_column=order_column)
    return int(df.loc[pair_keys.isin(in_full_keys), order_column].nunique())


LATE_ONTIME_ORDER_TABLE_COLUMNS = (
    "ORDERNUMBER",
    "COMPANYNAME",
    "CHANNEL_NAME",
    "ORDERDATE",
    "PICKINGFINISHTIME",
    "REQUIREDDESPATCHDATE",
    "DESPATCHDATE",
)

LATE_CUTOFF_ORDER_TABLE_COLUMNS = (
    "ORDERNUMBER",
    "COMPANYNAME",
    "CHANNEL_NAME",
    "ORDERDATE",
)


def _normalize_compliance_series(series: pd.Series) -> pd.Series:
    return series.astype("string").str.upper().str.strip()


def _despatched_orders_subset(
    df: pd.DataFrame,
    *,
    status_column: str = "ORDER_STATUS_NAME",
    despatched_value: str = "DESPATCHED",
) -> pd.DataFrame:
    if df is None or df.empty or status_column not in df.columns:
        return pd.DataFrame()
    work = df.copy()
    work[status_column] = _normalize_compliance_series(work[status_column])
    return work[work[status_column] == str(despatched_value).upper().strip()]


def _late_orders_at_order_level(
    despatched_df: pd.DataFrame,
    *,
    order_column: str,
    compliance_column: str,
    late_value: str = "LATE",
) -> pd.DataFrame:
    """One row per order where any line is LATE for the given compliance column."""
    empty_columns = list(despatched_df.columns) if not despatched_df.empty else []
    if despatched_df.empty or compliance_column not in despatched_df.columns:
        return pd.DataFrame(columns=empty_columns)

    work = despatched_df.copy()
    work[compliance_column] = _normalize_compliance_series(work[compliance_column])
    work = work[work[compliance_column].isin({"ON TIME", late_value})]
    if work.empty:
        return pd.DataFrame(columns=empty_columns)

    order_late = (
        work.groupby(order_column, dropna=False)[compliance_column]
        .apply(lambda statuses: late_value if (statuses == late_value).any() else None)
        .dropna()
    )
    if order_late.empty:
        return pd.DataFrame(columns=empty_columns)

    late_order_ids = order_late.index
    return work[work[order_column].isin(late_order_ids)]


def build_late_ontime_orders_table(
    df: pd.DataFrame,
    *,
    order_column: str = "ORDERNUMBER",
    status_column: str = "ORDER_STATUS_NAME",
    ontime_column: str = "ONTIME",
    despatched_value: str = "DESPATCHED",
) -> pd.DataFrame:
    """DESPATCHED orders with at least one line LATE on ONTIME (same criteria as KPI)."""
    empty = pd.DataFrame(columns=list(LATE_ONTIME_ORDER_TABLE_COLUMNS))
    if df is None or df.empty:
        return empty

    despatched_df = _despatched_orders_subset(
        df, status_column=status_column, despatched_value=despatched_value
    )
    late_lines = _late_orders_at_order_level(
        despatched_df,
        order_column=order_column,
        compliance_column=ontime_column,
    )
    if late_lines.empty:
        return empty

    order_level = (
        late_lines.groupby(order_column, as_index=False, dropna=False)
        .agg(
            COMPANYNAME=("COMPANYNAME", "first"),
            CHANNEL_NAME=("CHANNEL_NAME", "first"),
            ORDERDATE=("ORDERDATE", "first"),
            PICKINGFINISHTIME=("PICKINGFINISHTIME", "first"),
            REQUIREDDESPATCHDATE=("REQUIREDDESPATCHDATE", "first"),
            DESPATCHDATE=("DESPATCHDATE", "first"),
        )
        .sort_values("DESPATCHDATE", ascending=False, na_position="last")
    )

    for column in LATE_ONTIME_ORDER_TABLE_COLUMNS:
        if column not in order_level.columns:
            order_level[column] = None

    return order_level[list(LATE_ONTIME_ORDER_TABLE_COLUMNS)].reset_index(drop=True)


def late_ontime_order_ids(
    df: pd.DataFrame,
    *,
    order_column: str = "ORDERNUMBER",
) -> set[str]:
    table = build_late_ontime_orders_table(df, order_column=order_column)
    if table.empty or order_column not in table.columns:
        return set()
    return {str(value).strip() for value in table[order_column].tolist() if str(value).strip()}


def build_late_cutoff_orders_table(
    df: pd.DataFrame,
    *,
    order_column: str = "ORDERNUMBER",
    status_column: str = "ORDER_STATUS_NAME",
    cutoff_compliance_column: str = "CUTOFFTIMECOMPLIANCE",
    despatched_value: str = "DESPATCHED",
) -> pd.DataFrame:
    """DESPATCHED orders with at least one line LATE on CUTOFFTIMECOMPLIANCE."""
    empty = pd.DataFrame(columns=list(LATE_CUTOFF_ORDER_TABLE_COLUMNS))
    if df is None or df.empty:
        return empty

    despatched_df = _despatched_orders_subset(
        df, status_column=status_column, despatched_value=despatched_value
    )
    late_lines = _late_orders_at_order_level(
        despatched_df,
        order_column=order_column,
        compliance_column=cutoff_compliance_column,
    )
    if late_lines.empty:
        return empty

    order_level = (
        late_lines.groupby(order_column, as_index=False, dropna=False)
        .agg(
            COMPANYNAME=("COMPANYNAME", "first"),
            CHANNEL_NAME=("CHANNEL_NAME", "first"),
            ORDERDATE=("ORDERDATE", "first"),
        )
        .sort_values("ORDERDATE", ascending=False, na_position="last")
    )

    for column in LATE_CUTOFF_ORDER_TABLE_COLUMNS:
        if column not in order_level.columns:
            order_level[column] = None

    return order_level[list(LATE_CUTOFF_ORDER_TABLE_COLUMNS)].reset_index(drop=True)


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

