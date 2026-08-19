"""Agregaciones Brokerage desde ``primus_shipments_analytics``."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pandas as pd

from services.etl.primus_shipments_analytics_transform import (
    ETAPA_CANCELADO,
    ETAPA_EN_TRANSITO,
    ETAPA_FACTURADO,
    ETAPA_PENDIENTE_BOOKING,
)

FUNNEL_ETAPAS = [
    ETAPA_PENDIENTE_BOOKING,
    ETAPA_EN_TRANSITO,
    "3. Entregado / Por Facturar",
    ETAPA_FACTURADO,
    ETAPA_CANCELADO,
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
STATUS_ALL = "ALL"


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

    out = df.copy()
    if "bill_to_amount" not in out.columns:
        out["bill_to_amount"] = 0.0
    if "cost_amount" not in out.columns:
        out["cost_amount"] = None
    if "etapa" not in out.columns:
        out["etapa"] = "Sin clasificar"
    if "linea" not in out.columns:
        out["linea"] = "OTRO"
    if "third_party_name" not in out.columns:
        out["third_party_name"] = None
    if "lane" not in out.columns:
        out["lane"] = None
    if "cost_source" not in out.columns:
        out["cost_source"] = None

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
    transit_status: str | None = None,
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
    if transit_status and transit_status != STATUS_ALL:
        out = out[out["track_last_status_internal"] == transit_status]
    return out.copy()


def _month_labels(months: list[str]) -> list[str]:
    names = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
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
    lineas = sorted(
        {str(v) for v in prepared.get("linea", pd.Series(dtype=object)).dropna().unique() if v in {"LTL", "FTL"}}
    )
    min_d = prepared["book_date_iso"].dropna().min() if not prepared.empty else None
    max_d = prepared["book_date_iso"].dropna().max() if not prepared.empty else None
    last_sync: str | None = None
    if not prepared.empty and "db_updated_at" in prepared.columns:
        max_upd = pd.to_datetime(prepared["db_updated_at"], utc=True, errors="coerce").max()
        if not pd.isna(max_upd):
            last_sync = max_upd.to_pydatetime().isoformat()
    return {
        "rowCount": int(len(prepared)),
        "comerciales": comerciales,
        "clientes": clientes,
        "lineas": lineas,
        "dateFrom": min_d,
        "dateTo": max_d,
        "lastSync": last_sync,
        "defaultFilters": {
            "mode": MODE_ALL,
            "comercial": COMERCIAL_ALL,
            "client": CLIENT_ALL,
            "transitStatus": STATUS_ALL,
        },
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_summary(df: pd.DataFrame, *, mode: str, comercial: str) -> dict[str, Any]:
    data = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
    if data.empty:
        return {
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

    total_bill = float(data["bill_to_amount"].sum())
    total_cost = float(data.loc[~data["no_cost"], "cost_amount"].map(_safe_float).sum())
    margen_pct = ((total_bill - total_cost) / total_bill) if total_bill else 0.0
    months = sorted({m for m in data["month"].dropna().tolist() if m})
    promedio = total_bill / len(months) if months else 0.0
    last_month = months[-1] if months else None
    prev_month = months[-2] if len(months) > 1 else None
    last_usd = float(data.loc[data["month"] == last_month, "bill_to_amount"].sum()) if last_month else 0.0
    prev_usd = float(data.loc[data["month"] == prev_month, "bill_to_amount"].sum()) if prev_month else None

    pend = data[data["etapa"] == ETAPA_PENDIENTE_BOOKING]
    transit = data[data["etapa"] == ETAPA_EN_TRANSITO]
    cancel = data[data["etapa"] == ETAPA_CANCELADO]

    by_client = (
        data.dropna(subset=["third_party_name"])
        .groupby("third_party_name", as_index=False)["bill_to_amount"]
        .sum()
        .sort_values("bill_to_amount", ascending=False)
    )
    top5 = float(by_client.head(5)["bill_to_amount"].sum()) if not by_client.empty else 0.0

    funnel = []
    for etapa in FUNNEL_ETAPAS:
        rows = data[data["etapa"] == etapa]
        usd = float(rows["bill_to_amount"].sum())
        funnel.append(
            {
                "etapa": etapa,
                "linea": mode if mode != MODE_ALL else "ALL",
                "count": int(len(rows)),
                "usd": usd,
                "pct": (usd / total_bill) if total_bill else 0.0,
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


def build_charts(df: pd.DataFrame, *, mode: str, comercial: str) -> dict[str, Any]:
    # Mensual LTL vs FTL: respeta comercial, ignora filtro de línea (como el HTML).
    base = filter_brokerage_frame(
        prepare_brokerage_frame(df),
        mode=mode,
        comercial=comercial,
        ignore_mode=True,
    )
    months = sorted({m for m in base["month"].dropna().tolist() if m}) if not base.empty else []
    labels = _month_labels(months)

    def _series(linea: str) -> tuple[list[int], list[float]]:
        counts: list[int] = []
        usds: list[float] = []
        for m in months:
            chunk = base[(base["month"] == m) & (base["linea"] == linea)]
            counts.append(int(len(chunk)))
            usds.append(float(chunk["bill_to_amount"].sum()) if not chunk.empty else 0.0)
        return counts, usds

    ltl_c, ltl_u = _series("LTL")
    ftl_c, ftl_u = _series("FTL")
    monthly_table = []
    for i, m in enumerate(months):
        monthly_table.append(
            {
                "month": m,
                "label": labels[i],
                "ltlCount": ltl_c[i],
                "ltlUsd": ltl_u[i],
                "ftlCount": ftl_c[i],
                "ftlUsd": ftl_u[i],
                "totalCount": ltl_c[i] + ftl_c[i],
                "totalUsd": ltl_u[i] + ftl_u[i],
            }
        )

    # Tendencia por comercial (respeta mode)
    filtered = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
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

    return {
        "monthlyServices": {
            "months": months,
            "labels": labels,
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


def build_booking_rows(df: pd.DataFrame, *, mode: str, comercial: str) -> dict[str, Any]:
    data = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
    data = data[data["etapa"] == ETAPA_PENDIENTE_BOOKING].sort_values("days_pending", ascending=False)
    rows = [_row_payload(r) for _, r in data.iterrows()]
    with_cost = [r for r in rows if not r["noCost"]]
    return {
        "count": len(rows),
        "usdRisk": float(sum(r["billTo"] or 0 for r in rows)),
        "utilidadPotencial": float(sum((r["marginUsd"] or 0) for r in with_cost)),
        "rows": rows,
    }


def build_transit_rows(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    transit_status: str = STATUS_ALL,
) -> dict[str, Any]:
    data = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
    data = data[data["etapa"] == ETAPA_EN_TRANSITO]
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
    return {
        "statusFilters": status_counts,
        "totalCount": int(len(data)),
        "totalUsd": float(data["bill_to_amount"].sum()) if not data.empty else 0.0,
        "rows": [_row_payload(r) for _, r in data.iterrows()],
    }


def build_clients(
    df: pd.DataFrame,
    *,
    mode: str,
    comercial: str,
    client: str = CLIENT_ALL,
) -> dict[str, Any]:
    data = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
    if data.empty:
        return {
            "count": 0,
            "top5Pct": 0.0,
            "top10Pct": 0.0,
            "ranking": [],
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
        }

    return {
        "count": len(ranking),
        "top5Pct": (top5 / total) if total else 0.0,
        "top10Pct": (top10 / total) if total else 0.0,
        "ranking": ranking,
        "detail": detail,
    }


def build_ranking(df: pd.DataFrame, *, mode: str, comercial: str) -> dict[str, Any]:
    data = filter_brokerage_frame(prepare_brokerage_frame(df), mode=mode, comercial=comercial)
    if data.empty:
        return {"reps": [], "newClients": [], "lastMonthWithData": None}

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
        "lastMonthWithData": last_month,
    }
