"""Chart-ready data series extracted from KPI analytics (no Plotly)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from services import asn_analysis
from services import out_analysis


def _rolling_mean(values: list[float], window: int = 3) -> list[float]:
    if not values:
        return []
    s = pd.Series(values)
    return [round(float(v), 2) if not pd.isna(v) else 0.0 for v in s.rolling(window, min_periods=1).mean()]


def _period_labels_from_df(df: pd.DataFrame, period_col: str = "PERIOD") -> pd.DataFrame:
    out = df.copy()
    out["PERIOD_SORT"] = pd.PeriodIndex(out[period_col], freq="M").to_timestamp()
    out["PERIOD_LABEL"] = out["PERIOD_SORT"].dt.strftime("%b %Y")
    return out.sort_values("PERIOD_SORT").reset_index(drop=True)


def inbound_historical_chart_data(
    df_historical: pd.DataFrame,
    *,
    date_column: str,
    year_filter: str,
    type_filter: str | None,
    client_filter: str = "All",
) -> dict[str, Any]:
    """Historical chart series — prefers materialized views when available."""
    try:
        from services.kpi_mv import (
            fetch_inbound_expected_received_mv,
            fetch_inbound_orders_ontime_mv,
        )

        expected = fetch_inbound_expected_received_mv(
            client=client_filter,
            year=year_filter,
            type_filter=type_filter,
        )
        on_time = fetch_inbound_orders_ontime_mv(
            client=client_filter,
            year=year_filter,
            type_filter=type_filter,
        )
        if expected is not None and on_time is not None:
            return {"expectedReceived": expected, "ordersOnTime": on_time}
    except Exception:
        pass

    if df_historical is None or df_historical.empty:
        return {"expectedReceived": [], "ordersOnTime": []}

    df_tab = df_historical.copy()
    if type_filter and "TYPE" in df_tab.columns:
        df_tab["TYPE"] = df_tab["TYPE"].astype("string").str.upper().str.strip()
        df_tab = df_tab[df_tab["TYPE"] == str(type_filter).upper().strip()]

    dates = pd.to_datetime(df_tab[date_column], errors="coerce")
    df_tab = df_tab[dates.notna()].copy()
    dates = pd.to_datetime(df_tab[date_column], errors="coerce")

    if year_filter != "All":
        df_tab = df_tab[dates.dt.year == int(year_filter)].copy()

    expected_df = asn_analysis.calculate_expected_vs_received_by_period(
        df_tab,
        date_column=date_column,
        period="month",
        type_filter=type_filter,
    )
    orders_df = asn_analysis.calculate_orders_on_time_by_period(
        df_tab,
        date_column=date_column,
        period="month",
        type_filter=type_filter,
    )

    if expected_df.empty:
        return {"expectedReceived": [], "ordersOnTime": []}

    expected_df = _period_labels_from_df(expected_df)
    exp_expected = expected_df["QUANTITY_EXPECTED"].astype(float).tolist()
    exp_received = expected_df["QUANTITY_RECEIVED"].astype(float).tolist()

    result: dict[str, Any] = {
        "expectedReceived": [
            {
                "label": row["PERIOD_LABEL"],
                "expected": float(row["QUANTITY_EXPECTED"]),
                "received": float(row["QUANTITY_RECEIVED"]),
                "expectedTrend": _rolling_mean(exp_expected)[i],
                "receivedTrend": _rolling_mean(exp_received)[i],
            }
            for i, row in expected_df.iterrows()
        ],
        "ordersOnTime": [],
    }

    if orders_df.empty:
        return result

    orders_df = _period_labels_from_df(orders_df)
    total_orders = orders_df["TOTAL_ORDERS"].astype(float).tolist()
    on_time_pct = orders_df["ON_TIME_PCT"].astype(float).tolist()
    result["ordersOnTime"] = [
        {
            "label": row["PERIOD_LABEL"],
            "totalOrders": int(row["TOTAL_ORDERS"]),
            "onTimeOrders": int(row["ON_TIME_ORDERS"]),
            "lateOrders": int(row["LATE_ORDERS"]),
            "onTimePct": float(row["ON_TIME_PCT"]),
            "ordersTrend": _rolling_mean(total_orders)[i],
            "onTimePctTrend": _rolling_mean(on_time_pct)[i],
        }
        for i, row in orders_df.iterrows()
    ]
    return result


def outbound_monthly_despatched_series(
    df: pd.DataFrame,
    *,
    client_filter: str = "All",
    year_filter: str = "All",
) -> list[dict[str, Any]]:
    """Same aggregation as monthly despatch chart — prefers MV when available."""
    try:
        from services.kpi_mv import fetch_outbound_monthly_despatch_mv

        mv_rows = fetch_outbound_monthly_despatch_mv(client=client_filter, year=year_filter)
        if mv_rows is not None:
            return mv_rows
    except Exception:
        pass

    if df is None or df.empty:
        return []

    working = df.copy()
    status_col = "ORDER_STATUS_NAME" if "ORDER_STATUS_NAME" in working.columns else "ORDERSTATUS"
    if status_col not in working.columns:
        return []

    working[status_col] = working[status_col].astype("string").str.upper().str.strip()
    despatched = working[working[status_col] == "DESPATCHED"].copy()
    despatched["_despatch"] = pd.to_datetime(despatched["DESPATCHDATE"], errors="coerce")
    despatched = despatched.dropna(subset=["_despatch"])
    if despatched.empty:
        return []

    despatched["ONTIME"] = despatched["ONTIME"].astype("string").str.upper().str.strip()
    per_order = despatched.drop_duplicates(subset=["ORDERNUMBER"], keep="first")
    per_order["period"] = per_order["_despatch"].dt.to_period("M")

    rows: list[dict[str, Any]] = []
    for period in sorted(per_order["period"].dropna().unique()):
        sub = per_order[per_order["period"] == period]
        total = int(sub["ORDERNUMBER"].nunique())
        on_time = int(sub[sub["ONTIME"] == "ON TIME"]["ORDERNUMBER"].nunique())
        late = int(sub[sub["ONTIME"] == "LATE"]["ORDERNUMBER"].nunique())
        pct = round((on_time / total) * 100, 1) if total else 0.0
        rows.append(
            {
                "label": period.to_timestamp().strftime("%b %Y"),
                "totalOrders": total,
                "onTimeOrders": on_time,
                "lateOrders": late,
                "onTimePct": pct,
            }
        )

    pcts = [r["onTimePct"] for r in rows]
    if len(pcts) >= 2:
        trend = np.polyval(np.polyfit(np.arange(len(pcts)), pcts, 1), np.arange(len(pcts)))
        for i, r in enumerate(rows):
            r["onTimePctTrend"] = round(float(trend[i]), 1)
    else:
        for r in rows:
            r["onTimePctTrend"] = r["onTimePct"]
    return rows


def outbound_volume_series(df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    filtered = out_analysis._get_despatched_compliant_orders(  # noqa: SLF001
        df=df,
        order_column="ORDERNUMBER",
        despatch_date_column="DESPATCHDATE",
        ontime_column="ONTIME",
        status_column=None,
        despatched_value="DESPATCHED",
    )
    if isinstance(filtered, str) or filtered.empty:
        return {"units": [], "orders": [], "lines": []}

    working = filtered.copy()
    working["_date"] = pd.to_datetime(working["DESPATCHDATE"], errors="coerce")
    working["_period"] = working["_date"].dt.to_period("M")
    working["_label"] = working["_period"].dt.strftime("%b %Y")
    working["_qty"] = pd.to_numeric(working.get("ITEM_QUANTITY", 0), errors="coerce").fillna(0)

    grouped = (
        working.groupby(["_period", "_label"], as_index=False)
        .agg(
            units=("_qty", "sum"),
            orders=("ORDERNUMBER", "nunique"),
            lines=("ORDERNUMBER", "size"),
        )
        .sort_values("_period")
    )

    def _series(metric: str) -> list[dict[str, Any]]:
        vals = grouped[metric].astype(float).tolist()
        max_idx = int(grouped[metric].astype(float).idxmax()) if not grouped.empty else -1
        return [
            {
                "label": row["_label"],
                "value": float(row[metric]),
                "highlight": i == max_idx,
            }
            for i, (_, row) in enumerate(grouped.iterrows())
        ]

    return {"units": _series("units"), "orders": _series("orders"), "lines": _series("lines")}


def _empty_volume_pallets() -> dict[str, list[dict[str, Any]]]:
    return {"monthly": [], "daily": []}


def _despatched_order_parcels(df: pd.DataFrame) -> pd.DataFrame:
    """One row per order: MAX(NUMBEROFPARCELS) so line grain does not double-count."""
    empty = pd.DataFrame(columns=["ORDERNUMBER", "_date", "_parcels"])
    if df is None or df.empty or "NUMBEROFPARCELS" not in df.columns:
        return empty

    filtered = out_analysis._get_despatched_compliant_orders(  # noqa: SLF001
        df=df,
        order_column="ORDERNUMBER",
        despatch_date_column="DESPATCHDATE",
        ontime_column="ONTIME",
        status_column=None,
        despatched_value="DESPATCHED",
    )
    if isinstance(filtered, str) or filtered.empty:
        return empty

    working = filtered.copy()
    working["_date"] = pd.to_datetime(working["DESPATCHDATE"], errors="coerce")
    working["_parcels"] = pd.to_numeric(working["NUMBEROFPARCELS"], errors="coerce").fillna(0)
    working = working.dropna(subset=["_date", "ORDERNUMBER"])
    if working.empty:
        return empty

    return (
        working.groupby("ORDERNUMBER", as_index=False)
        .agg(_date=("_date", "max"), _parcels=("_parcels", "max"))
    )


def _pallets_grouped_series(
    per_order: pd.DataFrame,
    freq: str,
    label_fmt: str,
) -> list[dict[str, Any]]:
    if per_order.empty:
        return []

    working = per_order.copy()
    working["_period"] = working["_date"].dt.to_period(freq)
    working["_label"] = working["_period"].dt.strftime(label_fmt)
    grouped = (
        working.groupby(["_period", "_label"], as_index=False)
        .agg(pallets=("_parcels", "sum"))
        .sort_values("_period")
        .reset_index(drop=True)
    )
    if grouped.empty:
        return []

    max_idx = int(grouped["pallets"].astype(float).idxmax())
    return [
        {
            "label": str(row["_label"]),
            "value": float(row["pallets"]),
            "highlight": i == max_idx,
        }
        for i, row in grouped.iterrows()
    ]


def outbound_volume_pallets_series(
    df_daily: pd.DataFrame,
    df_monthly: pd.DataFrame | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Pallet volume from NUMBEROFPARCELS. Monthly ignores month filter; daily respects it."""
    monthly_src = df_monthly if df_monthly is not None else df_daily
    daily_orders = _despatched_order_parcels(df_daily)
    daily_fmt = "%d %b"
    if not daily_orders.empty:
        years = pd.to_datetime(daily_orders["_date"], errors="coerce").dt.year.nunique()
        if years > 1:
            daily_fmt = "%d %b %Y"
    return {
        "monthly": _pallets_grouped_series(
            _despatched_order_parcels(monthly_src),
            "M",
            "%b %Y",
        ),
        "daily": _pallets_grouped_series(daily_orders, "D", daily_fmt),
    }


def outbound_channel_pie(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or df.empty or "CHANNEL_NAME" not in df.columns:
        return []
    status_col = "ORDER_STATUS_NAME" if "ORDER_STATUS_NAME" in df.columns else "ORDERSTATUS"
    working = df.copy()
    working[status_col] = working[status_col].astype("string").str.upper().str.strip()
    working = working[working[status_col] == "DESPATCHED"]
    dedup = working.drop_duplicates(subset=["ORDERNUMBER"])
    channels = (
        dedup["CHANNEL_NAME"].astype("string").fillna("").str.strip().replace("", "Unknown")
    )
    counts = channels.value_counts().sort_values(ascending=False)
    total = int(counts.sum()) or 1
    return [
        {"name": str(name), "value": int(val), "percent": round(int(val) / total * 100, 1)}
        for name, val in counts.items()
    ]


def outbound_weekday_series(df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    if df is None or df.empty:
        return {"created": [], "despatched": []}

    def _by_weekday(date_col: str, despatched_only: bool) -> list[dict[str, Any]]:
        working = df.copy()
        if despatched_only:
            sc = "ORDER_STATUS_NAME" if "ORDER_STATUS_NAME" in working.columns else "ORDERSTATUS"
            working[sc] = working[sc].astype("string").str.upper().str.strip()
            working = working[working[sc] == "DESPATCHED"]
        working["_d"] = pd.to_datetime(working[date_col], errors="coerce")
        working = working.dropna(subset=["_d"])
        if working.empty:
            return []
        working["_wd"] = working["_d"].dt.day_name()
        order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        counts = working.groupby("_wd")["ORDERNUMBER"].nunique()
        return [{"day": d, "orders": int(counts.get(d, 0))} for d in order]

    return {
        "created": _by_weekday("ORDERDATE", False),
        "despatched": _by_weekday("DESPATCHDATE", True),
    }


def outbound_top10_clients_landers(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or df.empty or "FIRSTNAME" not in df.columns:
        return []
    working = out_analysis._despatched_orders_subset(  # noqa: SLF001
        df, status_column="ORDER_STATUS_NAME", despatched_value="DESPATCHED"
    )
    if working.empty:
        return []
    agg = (
        working.groupby("FIRSTNAME", as_index=False)
        .agg(orders=("ORDERNUMBER", "nunique"), items=("ITEM_QUANTITY", "sum"))
        .sort_values("orders", ascending=False)
        .head(10)
    )
    return [
        {"name": str(r["FIRSTNAME"]), "orders": int(r["orders"]), "items": int(r["items"])}
        for _, r in agg.iterrows()
    ]
