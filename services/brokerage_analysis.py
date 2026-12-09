"""Agregaciones Brokerage desde ``primus_shipments_analytics``."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import text

from services.database import engine
from services.etl.primus_shipments_analytics_transform import (
    ETAPA_CANCELADO,
    ETAPA_EN_TRANSITO,
    ETAPA_ENTREGADO,
    ETAPA_FACTURADO,
    ETAPA_PENDIENTE_BOOKING,
    ETAPA_SIN_CLASIFICAR,
    etapa_match_values,
    normalize_linea,
)

FUNNEL_ETAPAS = [
    ETAPA_CANCELADO,
    ETAPA_PENDIENTE_BOOKING,
    ETAPA_EN_TRANSITO,
    ETAPA_ENTREGADO,
    ETAPA_FACTURADO,
]

TRANSIT_STATUSES = [
    "PICKUP DISPATCHED",
    "ETA TO SHIPPER",
    "SHIPMENT IS IN TRANSIT",
    "FREIGHT ONHAND AT DESTINATION",
    "ON HAND AT DESTINATION TERMINAL",
    "SCHEDULED FOR DELIVERY",
]

MODE_ALL = "ALL"
COMERCIAL_ALL = "ALL"
CLIENT_ALL = "ALL"
BDM_ALL = "ALL"
ASSIGNED_BDM_ALL = "ALL"
STATUS_ALL = "ALL"

# ECharts USA map uses full state names (`web/public/geo/usa.json`).
_US_STATE_CODE_TO_NAME: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}
_US_STATE_NAME_TO_CODE: dict[str, str] = {v.upper(): k for k, v in _US_STATE_CODE_TO_NAME.items()}
_US_STATE_NAME_TO_CODE["DISTRICT OF COLUMBIA"] = "DC"
_US_STATE_NAME_TO_CODE["WASHINGTON DC"] = "DC"
_US_STATE_NAME_TO_CODE["WASHINGTON D.C."] = "DC"


def _normalize_us_state(raw: object) -> tuple[str, str] | None:
    """Return (full_name, code) for US states; None if unknown / empty."""
    if raw is None:
        return None
    try:
        if pd.isna(raw):
            return None
    except (TypeError, ValueError):
        pass
    text = str(raw).strip()
    if not text:
        return None
    upper = text.upper().replace(".", "")
    if len(upper) == 2 and upper in _US_STATE_CODE_TO_NAME:
        code = upper
        return _US_STATE_CODE_TO_NAME[code], code
    name_key = " ".join(upper.split())
    code = _US_STATE_NAME_TO_CODE.get(name_key)
    if code:
        return _US_STATE_CODE_TO_NAME[code], code
    # Title-case pass-through if already a known map name
    titled = text.title()
    if titled in _US_STATE_CODE_TO_NAME.values():
        code = _US_STATE_NAME_TO_CODE.get(titled.upper(), "")
        return titled, code or titled[:2].upper()
    return None


def _row_state_key(row: pd.Series) -> tuple[str, str] | None:
    """Prefer consignee (destination), fallback shipper (origin)."""
    for col in ("consignee_state", "shipper_state"):
        parsed = _normalize_us_state(row.get(col))
        if parsed:
            return parsed
    return None


def _row_profit_usd(row: pd.Series) -> float:
    profit = row.get("profit_usd_actual")
    if profit is None or (isinstance(profit, float) and pd.isna(profit)):
        bill = _safe_float(row.get("bill_to_amount"))
        cost = _safe_float(row.get("cost_amount"))
        return (bill - cost) if cost > 0 else 0.0
    return _safe_float(profit)


def build_top_lanes(df: pd.DataFrame, *, limit: int = 20) -> dict[str, Any]:
    """Top lanes by service count with weight/pieces and profit productivity ratios."""
    if df is None or df.empty or "lane" not in df.columns:
        return {"rows": []}

    buckets: dict[str, dict[str, Any]] = {}
    for _, row in df.iterrows():
        raw = row.get("lane")
        if raw is None or (isinstance(raw, float) and pd.isna(raw)):
            continue
        lane = str(raw).strip()
        if not lane:
            continue
        info = buckets.setdefault(
            lane,
            {
                "lane": lane,
                "count": 0,
                "revenue": 0.0,
                "profit": 0.0,
                "totalWeight": 0.0,
                "totalPieces": 0.0,
            },
        )
        info["count"] += 1
        info["revenue"] += _safe_float(row.get("bill_to_amount"))
        info["profit"] += _row_profit_usd(row)
        info["totalWeight"] += _safe_float(row.get("total_weight"))
        info["totalPieces"] += _safe_float(row.get("total_pieces"))

    rows: list[dict[str, Any]] = []
    for info in buckets.values():
        count_n = int(info["count"])
        profit = float(info["profit"])
        weight = float(info["totalWeight"])
        pieces = float(info["totalPieces"])
        rows.append(
            {
                "lane": info["lane"],
                "count": count_n,
                "revenue": float(info["revenue"]),
                "profit": profit,
                "totalWeight": weight,
                "totalPieces": pieces,
                "profitOrder": (profit / count_n) if count_n > 0 else 0.0,
                "profitWeight": (profit / weight) if weight > 0 else 0.0,
                "profitPieces": (profit / pieces) if pieces > 0 else 0.0,
                "profitPct": (profit / float(info["revenue"])) if float(info["revenue"]) else 0.0,
            }
        )

    rows.sort(key=lambda r: (r["count"], r["revenue"]), reverse=True)
    return {"rows": rows[:limit]}


def build_us_state_map(df: pd.DataFrame) -> dict[str, Any]:
    """Aggregate services / revenue / profit by US state for the map chart."""
    if df is None or df.empty:
        return {"states": []}

    buckets: dict[str, dict[str, Any]] = {}
    for _, row in df.iterrows():
        key = _row_state_key(row)
        if not key:
            continue
        name, code = key
        info = buckets.setdefault(
            name,
            {"state": name, "code": code, "count": 0, "revenue": 0.0, "profit": 0.0},
        )
        info["count"] += 1
        info["revenue"] += _safe_float(row.get("bill_to_amount"))
        profit = row.get("profit_usd_actual")
        if profit is None or (isinstance(profit, float) and pd.isna(profit)):
            # Fallback: bill - cost when actual profit missing
            bill = _safe_float(row.get("bill_to_amount"))
            cost = _safe_float(row.get("cost_amount"))
            if cost > 0:
                info["profit"] += bill - cost
        else:
            info["profit"] += _safe_float(profit)

    states = sorted(buckets.values(), key=lambda r: r["count"], reverse=True)
    return {"states": states}


def _safe_float(val: object, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        if pd.isna(val):
            return default
    except (TypeError, ValueError):
        pass
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _month_key(ts: object) -> str | None:
    if ts is None or (isinstance(ts, float) and pd.isna(ts)):
        return None
    try:
        parsed = pd.to_datetime(ts, utc=True, errors="coerce")
    except (TypeError, ValueError):
        return None
    if pd.isna(parsed):
        return None
    return f"{parsed.year:04d}-{parsed.month:02d}"


def _iso_date(ts: object) -> str | None:
    if ts is None:
        return None
    try:
        if pd.isna(ts):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(ts, datetime):
        return ts.date().isoformat()
    if isinstance(ts, date):
        return ts.isoformat()
    parsed = pd.to_datetime(ts, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.date().isoformat()


def prepare_brokerage_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza columnas calculadas para el dashboard."""
    if df is None or df.empty:
        return pd.DataFrame()

    from services.etl.primus_sales_rep import normalize_sales_rep_display_name

    out = df.copy()
    if "bill_to_amount" not in out.columns:
        out["bill_to_amount"] = 0.0
    if "cost_amount" not in out.columns:
        out["cost_amount"] = None
    if "etapa" not in out.columns:
        out["etapa"] = ETAPA_SIN_CLASIFICAR
    if "linea" not in out.columns:
        out["linea"] = "OTRO"
    if "third_party_name" not in out.columns:
        out["third_party_name"] = None
    if "lane" not in out.columns:
        out["lane"] = None
    if "cost_source" not in out.columns:
        out["cost_source"] = None
    if "user_name" in out.columns:
        out["user_name"] = out["user_name"].map(
            lambda v: normalize_sales_rep_display_name(v) if pd.notna(v) else None
        )
    if "bdm" not in out.columns:
        out["bdm"] = ""
    else:
        out["bdm"] = out["bdm"].map(lambda v: str(v).strip() if pd.notna(v) else "")
    if "assigned_bdm" not in out.columns:
        out["assigned_bdm"] = ""
    else:
        out["assigned_bdm"] = out["assigned_bdm"].map(
            lambda v: str(v).strip() if pd.notna(v) else ""
        )

    out["bill_to_amount"] = out["bill_to_amount"].map(lambda v: _safe_float(v, 0.0))
    out["month"] = out["track_book_date"].map(_month_key) if "track_book_date" in out.columns else None
    out["book_date_iso"] = out["track_book_date"].map(_iso_date) if "track_book_date" in out.columns else None
    out["no_cost"] = out["cost_amount"].isna() | (out["cost_amount"].map(_safe_float) <= 0)
    out["margin_usd"] = out.apply(
        lambda r: None
        if bool(r["no_cost"])
        else _safe_float(r["bill_to_amount"]) - _safe_float(r["cost_amount"]),
        axis=1,
    )
    out["margin_pct"] = out.apply(
        lambda r: None
        if r["margin_usd"] is None or _safe_float(r["bill_to_amount"]) <= 0
        else float(r["margin_usd"]) / _safe_float(r["bill_to_amount"]),
        axis=1,
    )

    max_date = None
    if "book_date_iso" in out.columns:
        dates = [d for d in out["book_date_iso"].tolist() if d]
        max_date = max(dates) if dates else None
    out["days_pending"] = 0
    if max_date:
        max_dt = date.fromisoformat(max_date)

        def _days(val: object) -> int:
            if not val or not isinstance(val, str):
                return 0
            try:
                return max(0, (max_dt - date.fromisoformat(val)).days)
            except ValueError:
                return 0

        out["days_pending"] = out["book_date_iso"].map(_days)

    return out


def filter_brokerage_frame(
    df: pd.DataFrame,
    *,
    mode: str = MODE_ALL,
    comercial: str = COMERCIAL_ALL,
    client: str | None = None,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    transit_status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    ignore_mode: bool = False,
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df
    if not ignore_mode and mode and mode != MODE_ALL:
        out = out[out["linea"] == mode]
    if comercial and comercial != COMERCIAL_ALL:
        out = out[out["user_name"] == comercial]
    if client and client != CLIENT_ALL:
        out = out[out["third_party_name"] == client]
    if bdm and bdm != BDM_ALL:
        out = out[out["bdm"] == bdm]
    if assigned_bdm and assigned_bdm != ASSIGNED_BDM_ALL:
        out = out[out["assigned_bdm"] == assigned_bdm]
    if transit_status and transit_status != STATUS_ALL:
        out = out[out["track_last_status_internal"] == transit_status]
    if date_from:
        out = out[out["book_date_iso"].notna() & (out["book_date_iso"] >= date_from)]
    if date_to:
        out = out[out["book_date_iso"].notna() & (out["book_date_iso"] <= date_to)]
    return out.copy()


def get_previous_sync_at() -> datetime | None:
    """Previous Primus analytics sync watermark (for funnel new-since-sync counts)."""
    try:
        from services.database import engine as db_engine

        with db_engine.connect() as conn:
            val = conn.execute(
                text("SELECT previous_sync_at FROM transport.sync_meta WHERE id = 1")
            ).scalar()
    except Exception:
        return None
    if val is None:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    try:
        parsed = pd.to_datetime(val, utc=True, errors="coerce")
    except (TypeError, ValueError):
        return None
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime()


def _count_new_since_sync(rows: pd.DataFrame, previous_sync: datetime | None) -> int:
    if previous_sync is None or rows.empty or "etapa_entered_at" not in rows.columns:
        return 0
    entered = pd.to_datetime(rows["etapa_entered_at"], utc=True, errors="coerce")
    threshold = pd.Timestamp(previous_sync)
    if threshold.tzinfo is None:
        threshold = threshold.tz_localize("UTC")
    return int((entered.notna() & (entered > threshold)).sum())


def _month_labels(months: list[str]) -> list[str]:
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    labels: list[str] = []
    for m in months:
        try:
            y, mo = m.split("-")
            labels.append(f"{names[int(mo) - 1]} {y[2:]}")
        except (ValueError, IndexError):
            labels.append(m)
    return labels


def build_meta_from_frame(df: pd.DataFrame) -> dict[str, Any]:
    prepared = prepare_brokerage_frame(df)
    comerciales = sorted(
        {str(v) for v in prepared.get("user_name", pd.Series(dtype=object)).dropna().unique() if str(v).strip()}
    )
    clientes = sorted(
        {
            str(v)
            for v in prepared.get("third_party_name", pd.Series(dtype=object)).dropna().unique()
            if str(v).strip()
        }
    )
    bdms = sorted(
        {str(v) for v in prepared.get("bdm", pd.Series(dtype=object)).dropna().unique() if str(v).strip()}
    )
    assigned_bdms = sorted(
        {
            str(v)
            for v in prepared.get("assigned_bdm", pd.Series(dtype=object)).dropna().unique()
            if str(v).strip()
        }
    )
    from services.finance_bl_lines import TRANSPORT_QUOTE_LINES

    lineas = list(TRANSPORT_QUOTE_LINES)
    min_d = prepared["book_date_iso"].dropna().min() if not prepared.empty else None
    max_d = prepared["book_date_iso"].dropna().max() if not prepared.empty else None
    years: set[int] = set()
    if not prepared.empty and "book_date_iso" in prepared.columns:
        for d in prepared["book_date_iso"].dropna().tolist():
            try:
                years.add(int(str(d)[:4]))
            except (TypeError, ValueError):
                continue
    today = date.today()
    years.add(today.year)
    last_sync: str | None = None
    if not prepared.empty and "db_updated_at" in prepared.columns:
        max_upd = pd.to_datetime(prepared["db_updated_at"], utc=True, errors="coerce").max()
        if not pd.isna(max_upd):
            last_sync = max_upd.to_pydatetime().isoformat()
    return {
        "rowCount": int(len(prepared)),
        "comerciales": comerciales,
        "clientes": clientes,
        "bdms": bdms,
        "assignedBdms": assigned_bdms,
        "lineas": lineas,
        "dateFrom": min_d,
        "dateTo": max_d,
        "years": sorted(years),
        "lastSync": last_sync,
        "defaultFilters": {
            "mode": MODE_ALL,
            "comercial": COMERCIAL_ALL,
            "client": CLIENT_ALL,
            "bdm": BDM_ALL,
            "assignedBdm": ASSIGNED_BDM_ALL,
            "transitStatus": STATUS_ALL,
            "year": today.year,
            "month": today.month,
        },
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_summary(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    data = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    empty = {
        "facturado": 0.0,
        "promedioMensual": 0.0,
        "margenPct": 0.0,
        "insight": "Sin shipments Primus para la selección actual.",
        "pendientesBooking": 0,
        "masAntiguoDias": 0,
        "enTransito": 0,
        "cancelados": 0,
        "clientesActivos": 0,
        "top5Pct": 0.0,
        "funnel": [],
        "lastMonth": None,
        "lastMonthUsd": 0.0,
    }
    if data.empty:
        return empty

    total_bill = float(data["bill_to_amount"].sum())
    total_n = int(len(data))
    total_cost = float(data.loc[~data["no_cost"], "cost_amount"].map(_safe_float).sum())
    margen_pct = ((total_bill - total_cost) / total_bill) if total_bill else 0.0
    months = sorted({m for m in data["month"].dropna().tolist() if m})
    promedio = total_bill / len(months) if months else 0.0
    last_month = months[-1] if months else None
    prev_month = months[-2] if len(months) > 1 else None
    last_usd = float(data.loc[data["month"] == last_month, "bill_to_amount"].sum()) if last_month else 0.0
    prev_usd = float(data.loc[data["month"] == prev_month, "bill_to_amount"].sum()) if prev_month else None

    pend = data[data["etapa"].isin(etapa_match_values(ETAPA_PENDIENTE_BOOKING))]
    transit = data[data["etapa"].isin(etapa_match_values(ETAPA_EN_TRANSITO))]
    cancel = data[data["etapa"].isin(etapa_match_values(ETAPA_CANCELADO))]

    by_client = (
        data.dropna(subset=["third_party_name"])
        .groupby("third_party_name", as_index=False)["bill_to_amount"]
        .sum()
        .sort_values("bill_to_amount", ascending=False)
    )
    top5 = float(by_client.head(5)["bill_to_amount"].sum()) if not by_client.empty else 0.0

    previous_sync = get_previous_sync_at()
    funnel = []
    for etapa in FUNNEL_ETAPAS:
        rows = data[data["etapa"].isin(etapa_match_values(etapa))]
        usd = float(rows["bill_to_amount"].sum())
        count_n = int(len(rows))
        funnel.append(
            {
                "etapa": etapa,
                "linea": mode if mode != MODE_ALL else "ALL",
                "count": count_n,
                "usd": usd,
                "pct": (count_n / total_n) if total_n else 0.0,
                "pctAmount": (usd / total_bill) if total_bill else 0.0,
                "newSinceSync": _count_new_since_sync(rows, previous_sync),
            }
        )

    trend = ""
    if prev_usd is not None and prev_usd > 0:
        delta = (last_usd - prev_usd) / prev_usd
        arrow = "↑" if delta >= 0 else "↓"
        trend = f" ({arrow} {abs(delta) * 100:.1f}% vs mes previo)"

    scope = "todas las líneas" if mode == MODE_ALL else mode
    if comercial != COMERCIAL_ALL:
        scope = f"{scope}, {comercial}"
    insight = (
        f"En el último mes con datos ({last_month or '—'}, {scope}) se facturaron "
        f"${last_usd:,.0f}{trend}. Promedio mensual ${promedio:,.0f} con margen "
        f"{margen_pct * 100:.1f}%."
    )
    if len(pend) > 0:
        insight += f" Hay {len(pend)} servicio(s) pendiente(s) de booking."

    return {
        "facturado": total_bill,
        "promedioMensual": promedio,
        "margenPct": margen_pct,
        "insight": insight,
        "pendientesBooking": int(len(pend)),
        "masAntiguoDias": int(pend["days_pending"].max()) if not pend.empty else 0,
        "enTransito": int(len(transit)),
        "cancelados": int(len(cancel)),
        "clientesActivos": int(len(by_client)),
        "top5Pct": (top5 / total_bill) if total_bill else 0.0,
        "funnel": funnel,
        "lastMonth": last_month,
        "lastMonthUsd": last_usd,
    }


def _row_growth_status(rows: list[dict[str, Any]]) -> list[dict[str, str | None]]:
    from qct.modules.transport.api import growth_status_rows

    if not rows:
        return []
    columns: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                columns.append(key)
    return growth_status_rows(columns, rows)


def _mom_ratio(current: float, previous: float | None) -> float | None:
    """Month-over-month growth ratio (0.12 = +12%). None if prior month missing/zero."""
    from qct.modules.transport.api import ratio

    return ratio(current, previous)


def _quickapp_monthly_line_metrics(
    *,
    date_from: str,
    date_to: str,
) -> dict[str, dict[str, dict[str, float]]]:
    """
    QuickApp executed services by calendar month + Transport line.

    Returns ``{month_key: {line: {count, usd, profit}}}``.
    Dedicated / Transfer / Drayage come from BI Smart services (not Primus).
    """
    from services.brokerage_quotes_panel import resolve_quickapp_quote_service_line
    from services.finance_bl_lines import TRANSPORT_QUOTE_LINES
    from services.finance_services_summary import (
        PAYLOAD_PRECIO_TOTAL,
        PAYLOAD_TIPO_SERVICIO,
        _payload_value,
    )

    sql = text(
        """
        SELECT fecha_solicitud, services_lines_name, row_payload
        FROM bi_smart_services_report_all
        WHERE services_lines_name IN (
                'FLORIDA LOCAL INLAND FREIGHT',
                'INTERSTATE INLAND FREIGHT'
            )
          AND fecha_solicitud IS NOT NULL
          AND fecha_solicitud::date >= :date_from
          AND fecha_solicitud::date <= :date_to
        """
    )
    out: dict[str, dict[str, dict[str, float]]] = {}
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                sql, {"date_from": date_from, "date_to": date_to}
            ).mappings().all()
    except Exception:
        return out

    allowed = set(TRANSPORT_QUOTE_LINES)
    for row in rows:
        payload = row.get("row_payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        line = resolve_quickapp_quote_service_line(
            str(row.get("services_lines_name") or ""),
            str(_payload_value(payload, PAYLOAD_TIPO_SERVICIO) or ""),
        )
        if not line or line not in allowed:
            continue
        month_key = _month_key(row.get("fecha_solicitud"))
        if not month_key:
            continue
        amount_raw = _payload_value(payload, PAYLOAD_PRECIO_TOTAL)
        try:
            usd = float(str(amount_raw).replace(",", "").strip()) if amount_raw not in (None, "") else 0.0
        except (TypeError, ValueError):
            usd = 0.0
        bucket = out.setdefault(month_key, {}).setdefault(
            line, {"count": 0.0, "usd": 0.0, "profit": 0.0}
        )
        bucket["count"] += 1.0
        bucket["usd"] += usd
        # QuickApp snapshot has no reliable cost here; profit tracks revenue for totals.
        bucket["profit"] += usd
    return out


def build_charts(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    from services.finance_bl_lines import TRANSPORT_QUOTE_LINES

    # Monthly all Transport lines: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage.
    base = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
        ignore_mode=True,
    )
    qa_metrics = _quickapp_monthly_line_metrics(
        date_from=date_from or "1970-01-01",
        date_to=date_to or "2100-12-31",
    )
    primus_months = (
        [m for m in base["month"].dropna().tolist() if m] if not base.empty else []
    )
    months = sorted({*primus_months, *qa_metrics.keys()})
    labels = _month_labels(months)
    chart_lines = list(TRANSPORT_QUOTE_LINES)

    def _series(linea: str) -> tuple[list[int], list[float], list[float]]:
        counts: list[int] = []
        usds: list[float] = []
        profits: list[float] = []
        for m in months:
            if linea in {"LTL", "FTL"}:
                chunk = (
                    base[(base["month"] == m) & (base["linea"] == linea)]
                    if not base.empty
                    else pd.DataFrame()
                )
                counts.append(int(len(chunk)))
                usds.append(float(chunk["bill_to_amount"].sum()) if not chunk.empty else 0.0)
                if chunk.empty:
                    profits.append(0.0)
                else:
                    profits.append(float(sum(_row_profit_usd(r) for _, r in chunk.iterrows())))
            else:
                bucket = qa_metrics.get(m, {}).get(linea, {})
                counts.append(int(bucket.get("count", 0)))
                usds.append(float(bucket.get("usd", 0.0)))
                profits.append(float(bucket.get("profit", 0.0)))
        return counts, usds, profits

    series_by_line = {line: _series(line) for line in chart_lines}
    ltl_c, ltl_u, ltl_p = series_by_line["LTL"]
    ftl_c, ftl_u, ftl_p = series_by_line["FTL"]
    counts_by_line = {line: series_by_line[line][0] for line in chart_lines}
    usd_by_line = {line: series_by_line[line][1] for line in chart_lines}

    monthly_table = []
    for i, m in enumerate(months):
        by_line: dict[str, dict[str, float | int | None]] = {}
        total_count = 0
        revenue = 0.0
        profit = 0.0
        for line in chart_lines:
            c, u, p = series_by_line[line]
            count_n = c[i]
            rev = u[i]
            prof = p[i]
            avg = (prof / count_n) if count_n else 0.0
            prev_rev = u[i - 1] if i > 0 else None
            prev_prof = p[i - 1] if i > 0 else None
            prev_avg = (p[i - 1] / c[i - 1]) if i > 0 and c[i - 1] else None
            by_line[line] = {
                "count": count_n,
                "usd": rev,
                "profit": prof,
                "profitPct": (prof / rev) if rev else 0.0,
                "revenueGrowth": _mom_ratio(rev, prev_rev),
                "profitGrowth": _mom_ratio(prof, prev_prof),
                "avgProfitService": avg,
                "avgProfitServiceGrowth": _mom_ratio(avg, prev_avg),
            }
            total_count += count_n
            revenue += rev
            profit += prof

        ltl_services = int(by_line["LTL"]["count"])
        ftl_services = int(by_line["FTL"]["count"])
        ltl_rev = float(by_line["LTL"]["usd"])
        ftl_rev = float(by_line["FTL"]["usd"])
        ltl_prof = float(by_line["LTL"]["profit"])
        ftl_prof = float(by_line["FTL"]["profit"])
        prev_revenue = None
        prev_profit = None
        if i > 0:
            prev_revenue = sum(series_by_line[line][1][i - 1] for line in chart_lines)
            prev_profit = sum(series_by_line[line][2][i - 1] for line in chart_lines)
        monthly_table.append(
            {
                "month": m,
                "label": labels[i],
                "byLine": by_line,
                "ltlCount": ltl_services,
                "ltlUsd": ltl_rev,
                "ltlProfit": ltl_prof,
                "ltlProfitPct": by_line["LTL"]["profitPct"],
                "ltlRevenueGrowth": by_line["LTL"]["revenueGrowth"],
                "ltlProfitGrowth": by_line["LTL"]["profitGrowth"],
                "ltlAvgProfitService": by_line["LTL"]["avgProfitService"],
                "ltlAvgProfitServiceGrowth": by_line["LTL"]["avgProfitServiceGrowth"],
                "ftlCount": ftl_services,
                "ftlUsd": ftl_rev,
                "ftlProfit": ftl_prof,
                "ftlProfitPct": by_line["FTL"]["profitPct"],
                "ftlRevenueGrowth": by_line["FTL"]["revenueGrowth"],
                "ftlProfitGrowth": by_line["FTL"]["profitGrowth"],
                "ftlAvgProfitService": by_line["FTL"]["avgProfitService"],
                "ftlAvgProfitServiceGrowth": by_line["FTL"]["avgProfitServiceGrowth"],
                "totalCount": total_count,
                "totalUsd": revenue,
                "revenue": revenue,
                "profit": profit,
                "profitPct": (profit / revenue) if revenue else 0.0,
                "revenueGrowth": _mom_ratio(revenue, prev_revenue),
                "profitGrowth": _mom_ratio(profit, prev_profit),
            }
        )

    # Tendencia por comercial (respeta mode)
    filtered = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    reps = sorted(
        {str(v) for v in filtered.get("user_name", pd.Series(dtype=object)).dropna().unique() if str(v).strip()}
    )
    rep_months = sorted({m for m in filtered["month"].dropna().tolist() if m}) if not filtered.empty else []
    rep_trend = {
        "months": rep_months,
        "labels": _month_labels(rep_months),
        "series": [],
    }
    for rep in reps:
        vals = [
            float(filtered.loc[(filtered["month"] == m) & (filtered["user_name"] == rep), "bill_to_amount"].sum())
            for m in rep_months
        ]
        rep_trend["series"].append({"name": rep, "values": vals})

    # Clientes nuevos por mes
    first_month: dict[str, str] = {}
    if not filtered.empty:
        for _, row in filtered.dropna(subset=["third_party_name", "month"]).sort_values("month").iterrows():
            client = str(row["third_party_name"])
            month = str(row["month"])
            if client not in first_month:
                first_month[client] = month
    new_by_month = {m: 0 for m in rep_months}
    for month in first_month.values():
        if month in new_by_month:
            new_by_month[month] += 1

    from qct.modules.transport.api import mode_revenue

    return {
        "monthlyServices": {
            "months": months,
            "labels": labels,
            "lines": chart_lines,
            "countsByLine": counts_by_line,
            "usdByLine": usd_by_line,
            "modeRevenue": mode_revenue(usd_by_line, mode=mode),
            "ltlCounts": ltl_c,
            "ftlCounts": ftl_c,
            "ltlUsd": ltl_u,
            "ftlUsd": ftl_u,
            "table": monthly_table,
        },
        "repTrend": rep_trend,
        "newClientsByMonth": {
            "months": rep_months,
            "labels": _month_labels(rep_months),
            "counts": [new_by_month[m] for m in rep_months],
        },
        "usStateMap": build_us_state_map(filtered),
        "topLanes": build_top_lanes(filtered),
    }


def _row_payload(r: pd.Series) -> dict[str, Any]:
    no_cost = bool(r.get("no_cost"))
    bill = _safe_float(r.get("bill_to_amount"))
    cost = None if no_cost else _safe_float(r.get("cost_amount"))
    margin = None if no_cost else bill - (cost or 0.0)
    margin_pct = None if margin is None or bill <= 0 else margin / bill
    return {
        "bolId": int(r["bol_id"]) if pd.notna(r.get("bol_id")) else None,
        "bolNumber": None if pd.isna(r.get("bol_number")) else str(r.get("bol_number")),
        "date": r.get("book_date_iso"),
        "estPuDate": _iso_date(r.get("pickup_date_estimated")),
        "dueDate": _iso_date(r.get("delivery_date_estimated")),
        "daysPending": int(r.get("days_pending") or 0),
        "linea": r.get("linea"),
        "comercial": None if pd.isna(r.get("user_name")) else str(r.get("user_name")),
        "thirdParty": None if pd.isna(r.get("third_party_name")) else str(r.get("third_party_name")),
        "lane": None if pd.isna(r.get("lane")) else str(r.get("lane")),
        "estado": None
        if pd.isna(r.get("track_last_status_internal"))
        else str(r.get("track_last_status_internal")),
        "etapa": r.get("etapa"),
        "billTo": bill,
        "cost": cost,
        "costSource": None if pd.isna(r.get("cost_source")) else str(r.get("cost_source")),
        "noCost": no_cost,
        "marginUsd": margin,
        "marginPct": margin_pct,
        "carrier": None if pd.isna(r.get("vendor_name")) else str(r.get("vendor_name")),
        "month": r.get("month"),
    }


def build_booking_rows(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    data = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    data = data[data["etapa"].isin(etapa_match_values(ETAPA_PENDIENTE_BOOKING))].sort_values(
        "days_pending", ascending=False
    )
    rows = [_row_payload(r) for _, r in data.iterrows()]
    with_cost = [r for r in rows if not r["noCost"]]
    return {
        "count": len(rows),
        "usdRisk": float(sum(r["billTo"] or 0 for r in rows)),
        "utilidadPotencial": float(sum((r["marginUsd"] or 0) for r in with_cost)),
        "rows": rows,
        "growthStatus": _row_growth_status(rows),
    }


def build_transit_rows(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    transit_status: str = STATUS_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    data = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    data = data[data["etapa"].isin(etapa_match_values(ETAPA_EN_TRANSITO))]
    status_counts = []
    for st in TRANSIT_STATUSES:
        chunk = data[data["track_last_status_internal"] == st]
        if chunk.empty:
            continue
        status_counts.append(
            {
                "status": st,
                "count": int(len(chunk)),
                "usd": float(chunk["bill_to_amount"].sum()),
            }
        )
    if transit_status and transit_status != STATUS_ALL:
        data = data[data["track_last_status_internal"] == transit_status]
    data = data.sort_values("delivery_date_estimated", ascending=True, na_position="last")
    rows = [_row_payload(r) for _, r in data.iterrows()]
    return {
        "statusFilters": status_counts,
        "totalCount": int(len(data)),
        "totalUsd": float(data["bill_to_amount"].sum()) if not data.empty else 0.0,
        "rows": rows,
        "growthStatus": _row_growth_status(rows),
    }


def build_clients(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    client: str = CLIENT_ALL,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    data = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    if data.empty:
        return {
            "count": 0,
            "top5Pct": 0.0,
            "top10Pct": 0.0,
            "ranking": [],
            "growthStatus": [],
            "detail": None,
        }

    total = float(data["bill_to_amount"].sum())
    by_client: dict[str, dict[str, Any]] = {}
    for _, r in data.dropna(subset=["third_party_name"]).iterrows():
        name = str(r["third_party_name"])
        info = by_client.setdefault(name, {"usd": 0.0, "count": 0, "reps": {}, "lineas": {}})
        bill = _safe_float(r["bill_to_amount"])
        info["usd"] += bill
        info["count"] += 1
        rep = str(r["user_name"]) if pd.notna(r.get("user_name")) else "Sin asignar"
        info["reps"][rep] = info["reps"].get(rep, 0.0) + bill
        linea = str(r.get("linea") or "OTRO")
        info["lineas"][linea] = info["lineas"].get(linea, 0) + 1

    ranking = []
    for name, info in by_client.items():
        main_rep = sorted(info["reps"].items(), key=lambda x: x[1], reverse=True)
        lineas = list(info["lineas"].keys())
        ranking.append(
            {
                "client": name,
                "linea": "Mixta" if len(lineas) > 1 else (lineas[0] if lineas else "—"),
                "comercial": main_rep[0][0] if main_rep else "—",
                "count": info["count"],
                "usd": info["usd"],
                "pct": (info["usd"] / total) if total else 0.0,
            }
        )
    ranking.sort(key=lambda x: x["usd"], reverse=True)
    cum = 0.0
    for row in ranking:
        cum += row["pct"]
        row["cumPct"] = cum

    top5 = sum(r["usd"] for r in ranking[:5])
    top10 = sum(r["usd"] for r in ranking[:10])

    detail = None
    if client and client != CLIENT_ALL:
        subset = data[data["third_party_name"] == client]
        usd = float(subset["bill_to_amount"].sum()) if not subset.empty else 0.0
        cost = float(subset.loc[~subset["no_cost"], "cost_amount"].map(_safe_float).sum()) if not subset.empty else 0.0
        reps: dict[str, float] = {}
        for _, r in subset.iterrows():
            rep = str(r["user_name"]) if pd.notna(r.get("user_name")) else "Sin asignar"
            reps[rep] = reps.get(rep, 0.0) + _safe_float(r["bill_to_amount"])
        main = sorted(reps.items(), key=lambda x: x[1], reverse=True)
        first = subset["book_date_iso"].dropna().min() if not subset.empty else None
        months = sorted({m for m in subset["month"].dropna().tolist() if m})
        running = 0.0
        cumulative = []
        for m in months:
            running += float(subset.loc[subset["month"] == m, "bill_to_amount"].sum())
            cumulative.append({"month": m, "usd": running})
        by_linea = []
        for linea, chunk in subset.groupby("linea"):
            l_usd = float(chunk["bill_to_amount"].sum())
            l_cost = float(chunk.loc[~chunk["no_cost"], "cost_amount"].map(_safe_float).sum())
            by_linea.append(
                {
                    "linea": str(linea),
                    "count": int(len(chunk)),
                    "usd": l_usd,
                    "margenPct": ((l_usd - l_cost) / l_usd) if l_usd else 0.0,
                }
            )
        detail = {
            "client": client,
            "usd": usd,
            "count": int(len(subset)),
            "margenPct": ((usd - cost) / usd) if usd else 0.0,
            "comercialPrincipal": main[0][0] if main else "—",
            "antiguedad": first,
            "cumulative": cumulative,
            "byLinea": by_linea,
            "growthStatus": _row_growth_status(by_linea),
        }

    return {
        "count": len(ranking),
        "top5Pct": (top5 / total) if total else 0.0,
        "top10Pct": (top10 / total) if total else 0.0,
        "ranking": ranking,
        "growthStatus": _row_growth_status(ranking),
        "detail": detail,
    }


def build_ranking(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    bdm: str = BDM_ALL,
    assigned_bdm: str = ASSIGNED_BDM_ALL,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    data = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        bdm=bdm,
        assigned_bdm=assigned_bdm,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    if data.empty:
        return {"reps": [], "newClients": [], "growthStatus": [], "newClientsGrowthStatus": [], "lastMonthWithData": None}

    reps_map: dict[str, dict[str, Any]] = {}
    for _, r in data.iterrows():
        rep = str(r["user_name"]) if pd.notna(r.get("user_name")) else "Sin asignar"
        linea = str(r.get("linea") or "OTRO")
        key = f"{rep}||{linea}"
        info = reps_map.setdefault(
            key,
            {"comercial": rep, "linea": linea, "count": 0, "usd": 0.0, "margin": 0.0},
        )
        bill = _safe_float(r["bill_to_amount"])
        info["count"] += 1
        info["usd"] += bill
        if not bool(r.get("no_cost")):
            info["margin"] += bill - _safe_float(r.get("cost_amount"))

    reps = []
    for info in reps_map.values():
        usd = info["usd"]
        reps.append(
            {
                "comercial": info["comercial"],
                "linea": info["linea"],
                "count": info["count"],
                "usd": usd,
                "margenUsd": info["margin"],
                "margenPct": (info["margin"] / usd) if usd else 0.0,
                "ticketProm": (usd / info["count"]) if info["count"] else 0.0,
            }
        )
    reps.sort(key=lambda x: x["usd"], reverse=True)

    first_record: dict[str, pd.Series] = {}
    for _, r in data.dropna(subset=["third_party_name", "month"]).sort_values(
        ["month", "book_date_iso"], ascending=True
    ).iterrows():
        client = str(r["third_party_name"])
        if client not in first_record:
            first_record[client] = r

    months = sorted({m for m in data["month"].dropna().tolist() if m})
    last_month = months[-1] if months else None
    new_clients = []
    if last_month:
        for client, r in first_record.items():
            if str(r["month"]) != last_month:
                continue
            new_clients.append(
                {
                    "client": client,
                    "linea": r.get("linea"),
                    "comercial": None if pd.isna(r.get("user_name")) else str(r.get("user_name")),
                    "firstDate": r.get("book_date_iso"),
                    "usd": _safe_float(r.get("bill_to_amount")),
                }
            )
        new_clients.sort(key=lambda x: x["usd"], reverse=True)

    return {
        "reps": reps,
        "newClients": new_clients,
        "growthStatus": _row_growth_status(reps),
        "newClientsGrowthStatus": _row_growth_status(new_clients),
        "lastMonthWithData": last_month,
    }


_QUOTES_VS_BOOKED_COUNT_SQL = text(
    """
    SELECT
        COUNT(*) AS quoted,
        COUNT(booked.cost_quote_id) AS booked
    FROM staging.primus_quote q
    LEFT JOIN (
        SELECT DISTINCT cost_quote_id
        FROM staging.primus_shipment
        WHERE cost_quote_id IS NOT NULL
    ) booked ON booked.cost_quote_id = q.cost_quote_id
    WHERE q.quote_date >= :date_from
      AND q.quote_date <= :date_to
    """
)

_QUOTES_VS_BOOKED_PAGE_SQL = text(
    """
    SELECT
        q.quote_date,
        q.quote_number,
        q.cost_quote_id,
        q.customer_quote_id,
        q.origin_zipcode,
        q.destination_zipcode,
        q.total_pieces,
        q.total_weight,
        q.uom,
        q.vendor_name,
        q.vendor_scac,
        q.total AS quote_total,
        booked.bol_numbers,
        booked.shipment_modes,
        booked.sales_reps
    FROM staging.primus_quote q
    LEFT JOIN LATERAL (
        SELECT
            string_agg(DISTINCT s.bol_number, ', ' ORDER BY s.bol_number) AS bol_numbers,
            string_agg(DISTINCT s.shipment_mode, ', ' ORDER BY s.shipment_mode) AS shipment_modes,
            string_agg(DISTINCT s.user_name, ', ' ORDER BY s.user_name) AS sales_reps
        FROM staging.primus_shipment s
        WHERE s.cost_quote_id = q.cost_quote_id
    ) booked ON TRUE
    WHERE q.quote_date >= :date_from
      AND q.quote_date <= :date_to
    ORDER BY q.quote_date NULLS LAST, q.quote_number NULLS LAST, q.cost_quote_id
    LIMIT :limit OFFSET :offset
    """
)


def build_quotes_vs_booked(
    *,
    year: int,
    month: int,
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """
    Quotes of a calendar month crossed with Book, one page at a time.

    Join key: ``primus_quotes.cost_quote_id`` = ``primus_shipments.cost_quote_id``
    (Book field ``accountingInformation.costQuoteId``).

    Cost-quote API does not send line or sales rep; those come from the matched booking.
    The page is paginated so Transport does not stream thousands of rows.
    """
    import calendar

    last_day = calendar.monthrange(year, month)[1]
    date_from = date(year, month, 1)
    date_to = date(year, month, last_day)
    page = max(1, int(page))
    page_size = min(200, max(1, int(page_size)))
    offset = (page - 1) * page_size
    params = {"date_from": date_from, "date_to": date_to}
    with engine.connect() as conn:
        counts = conn.execute(_QUOTES_VS_BOOKED_COUNT_SQL, params).mappings().one()
        result = conn.execute(
            _QUOTES_VS_BOOKED_PAGE_SQL,
            {**params, "limit": page_size, "offset": offset},
        )
        raw_rows = result.mappings().all()

    from services.brokerage_quotes_panel import classify_primus_quote_line

    rows: list[dict[str, Any]] = []
    for row in raw_rows:
        # Cost-quote API: vendor name FTL → Line FTL; otherwise LTL.
        # Booked shipment modes are kept as secondary signal when vendor is not FTL
        # and a booking exists with an explicit mode.
        vendor_line = classify_primus_quote_line(row["vendor_name"])
        modes = str(row["shipment_modes"] or "")
        line_parts = []
        for part in modes.split(","):
            linea = normalize_linea(part.strip()) if part.strip() else None
            if linea and linea not in line_parts and linea != "OTRO":
                line_parts.append(linea)
        if vendor_line == "FTL":
            line = "FTL"
        elif line_parts:
            line = ", ".join(line_parts)
        else:
            line = vendor_line
        is_booked = bool(row["bol_numbers"])
        quote_date = row["quote_date"]
        rows.append(
            {
                "quoteDate": quote_date.isoformat() if hasattr(quote_date, "isoformat") else quote_date,
                "quoteNumber": None if row["quote_number"] is None else str(row["quote_number"]),
                "costQuoteId": int(row["cost_quote_id"]) if row["cost_quote_id"] is not None else None,
                "customerQuoteId": (
                    int(row["customer_quote_id"]) if row["customer_quote_id"] is not None else None
                ),
                "originZip": row["origin_zipcode"],
                "destinationZip": row["destination_zipcode"],
                "pieces": row["total_pieces"],
                "weight": float(row["total_weight"]) if row["total_weight"] is not None else None,
                "uom": row["uom"],
                "vendor": row["vendor_name"],
                "scac": row["vendor_scac"],
                "quoteTotal": float(row["quote_total"]) if row["quote_total"] is not None else None,
                "line": line,
                "salesRep": row["sales_reps"],
                "booked": is_booked,
                "bolNumbers": row["bol_numbers"],
            }
        )
    quoted = int(counts["quoted"] or 0)
    return {
        "rows": rows,
        "quoted": quoted,
        "booked": int(counts["booked"] or 0),
        "year": year,
        "month": month,
        "page": page,
        "pageSize": page_size,
        "totalRows": quoted,
        "totalPages": max(1, (quoted + page_size - 1) // page_size) if quoted else 0,
    }
