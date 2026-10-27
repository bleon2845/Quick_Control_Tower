"""Transport Quotes panel: Primus + QuickApp cards and unified quote table."""

from __future__ import annotations

import calendar
import re
import unicodedata
from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import text

from services.database import engine
from services.finance_bl_lines import (
    BL_DEDICATED,
    BL_DRAYAGE,
    BL_TRANSFER,
    TRANSPORT_QUOTE_LINES,
)
from services.finance_newcustomer_gauges import card_ranking_colors

# Card order in the Quotes tab.
QUOTE_CARD_LINES: tuple[str, ...] = TRANSPORT_QUOTE_LINES

_TRANSFER_TIPOS = frozenset({"AIRPORT TRANSFER", "FTL", "LTL"})
_DEDICATED_TIPOS = frozenset({"DEDICATED", "DISTRIBUTION"})
_FLORIDA_LOCAL = "FLORIDA LOCAL INLAND FREIGHT"
_INTERSTATE = "INTERSTATE INLAND FREIGHT"

_STOP_CITY_RE = re.compile(r"CITY:\s*([^,|]+)", re.IGNORECASE)
_ADDR_STATE_ZIP_RE = re.compile(r",\s*([A-Za-z]{2})\s+(\d{5})(?:-\d{4})?\b")
_PACKAGES_PIECES_RE = re.compile(r"^(\d+)")
_PACKAGES_WEIGHT_RE = re.compile(r"([\d.]+)\s*Kg", re.IGNORECASE)


def _normalize_key(value: str | None) -> str:
    text_val = str(value or "").strip().upper()
    text_val = (
        unicodedata.normalize("NFKD", text_val)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return " ".join(text_val.split()).rstrip(".")


def classify_primus_quote_line(vendor_name: str | None) -> str:
    """
    Primus Cost Quote line from vendorInformation.name.

    When vendor equals ``FTL`` (case-insensitive), Line = FTL; otherwise LTL.
    """
    if _normalize_key(vendor_name) == "FTL":
        return "FTL"
    return "LTL"


def resolve_quickapp_quote_service_line(
    service_line: str | None,
    service_type: str | None,
    bl: str | None = None,
) -> str | None:
    """
    Map QuickApp (BI Smart quotations) rows to Transport card lines:
    Dedicated, Transfer, Drayage.

    Uses the same tipo rules as Finances services summary for Florida Local /
    Interstate inland freight.
    """
    line = _normalize_key(service_line)
    tipo = _normalize_key(service_type)
    stored = _normalize_key(bl)

    if stored == BL_DRAYAGE or (line == _normalize_key(_INTERSTATE) and tipo == "DRAYAGE"):
        return BL_DRAYAGE

    if line == _normalize_key(_FLORIDA_LOCAL) or stored in {
        "LOCAL",
        "DISTRIBUTION",
        BL_TRANSFER,
        BL_DEDICATED,
    }:
        if tipo in _DEDICATED_TIPOS or stored in {"DISTRIBUTION", BL_DEDICATED}:
            return BL_DEDICATED
        if tipo in _TRANSFER_TIPOS or stored in {"LOCAL", BL_TRANSFER}:
            return BL_TRANSFER
        if stored == BL_DEDICATED:
            return BL_DEDICATED
        if stored == BL_TRANSFER:
            return BL_TRANSFER

    return None


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def _growth_pct(current: float, prior: float) -> float | None:
    if prior == 0:
        return None if current == 0 else 100.0
    return ((current - prior) / prior) * 100.0


def _zip5(value: str | None) -> str | None:
    digits = re.sub(r"[^0-9]", "", str(value or ""))
    if len(digits) < 5:
        return None
    return digits[:5]


def _parse_stop_locations(
    stops_text: str | None,
) -> tuple[dict[str, str | None], dict[str, str | None]]:
    """First/last stop → city, state, zip (from CITY: and ADDRESS ``, ST ZIP``)."""
    empty = {"city": None, "state": None, "zip": None}
    if not stops_text:
        return empty.copy(), empty.copy()

    segments = [s.strip() for s in str(stops_text).split("|") if s.strip()]
    if not segments:
        return empty.copy(), empty.copy()

    def _one(segment: str) -> dict[str, str | None]:
        city_m = _STOP_CITY_RE.search(segment)
        st_zip_m = _ADDR_STATE_ZIP_RE.search(segment)
        return {
            "city": city_m.group(1).strip() if city_m else None,
            "state": st_zip_m.group(1).upper() if st_zip_m else None,
            "zip": st_zip_m.group(2) if st_zip_m else None,
        }

    origin = _one(segments[0])
    destination = _one(segments[-1] if len(segments) > 1 else segments[0])
    return origin, destination


def _parse_packages(packages: str | None) -> tuple[str | None, float | None]:
    if not packages:
        return None, None
    text_val = str(packages)
    pieces_m = _PACKAGES_PIECES_RE.search(text_val.strip())
    weight_m = _PACKAGES_WEIGHT_RE.search(text_val)
    pieces = pieces_m.group(1) if pieces_m else None
    weight = float(weight_m.group(1)) if weight_m else None
    return pieces, weight


def _iso_ts(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


# Row-level Primus quotes for cards (dedupe in Python before aggregating).
_PRIMUS_CARD_ROWS_SQL = text(
    """
    SELECT
        CASE
            WHEN UPPER(TRIM(COALESCE(q.vendor_name, ''))) = 'FTL' THEN 'FTL'
            ELSE 'LTL'
        END AS line,
        date_trunc('month', q.quote_date)::date AS month_start,
        q.quote_date,
        q.total AS quote_value,
        q.total_pieces AS pieces,
        q.total_weight AS weight,
        q.origin_zipcode AS origin_zip,
        q.destination_zipcode AS destination_zip,
        COALESCE(q.quote_number, q.cost_quote_id::text) AS quote_id,
        (
            SELECT string_agg(DISTINCT s.bol_number, ', ' ORDER BY s.bol_number)
            FROM primus_shipments s
            WHERE s.cost_quote_id = q.cost_quote_id
              AND NULLIF(TRIM(s.bol_number), '') IS NOT NULL
        ) AS service_number
    FROM primus_quotes q
    WHERE q.quote_date >= :range_from
      AND q.quote_date <= :range_to
    """
)

_QUICKAPP_MONTH_ROWS_SQL = text(
    """
    SELECT
        service_line,
        service_type,
        bl,
        date_trunc('month', quote_date)::date AS month_start,
        COALESCE(
            (row_payload->>'quotation_total_invoice_value')::float,
            0
        ) AS quote_value
    FROM quickapp_quotes
    WHERE quote_date >= :range_from
      AND quote_date <= :range_to
      AND quote_date IS NOT NULL
    """
)

_LAST_SYNC_SQL = text(
    """
    SELECT
        (SELECT MAX(synced_at) FROM primus_quotes) AS primus_synced_at,
        (SELECT MAX(synced_at) FROM quickapp_quotes) AS quickapp_synced_at
    """
)

# ZIP → city/state from Primus shipments + public quote locations catalog.
_ZIP_REF_CTE = """
WITH zip_parts AS (
    SELECT
        LEFT(REGEXP_REPLACE(COALESCE(shipper_zipcode, ''), '[^0-9]', '', 'g'), 5) AS zip5,
        NULLIF(UPPER(TRIM(shipper_city)), '') AS city,
        NULLIF(UPPER(TRIM(shipper_state)), '') AS state
    FROM primus_shipments
    WHERE shipper_zipcode IS NOT NULL
    UNION ALL
    SELECT
        LEFT(REGEXP_REPLACE(COALESCE(consignee_zipcode, ''), '[^0-9]', '', 'g'), 5),
        NULLIF(UPPER(TRIM(consignee_city)), ''),
        NULLIF(UPPER(TRIM(consignee_state)), '')
    FROM primus_shipments
    WHERE consignee_zipcode IS NOT NULL
    UNION ALL
    SELECT
        LEFT(REGEXP_REPLACE(COALESCE(zip_code, ''), '[^0-9]', '', 'g'), 5),
        NULLIF(UPPER(TRIM(city)), ''),
        NULLIF(UPPER(TRIM(state_code)), '')
    FROM public_quote_locations
    WHERE zip_code IS NOT NULL
),
zip_ref AS (
    SELECT zip5, MAX(city) AS city, MAX(state) AS state
    FROM zip_parts
    WHERE LENGTH(zip5) = 5
    GROUP BY zip5
)
"""

_UNIFIED_PRIMUS_PAGE_SQL = text(
    f"""
    {_ZIP_REF_CTE}
    SELECT
        'Primus' AS data_origin,
        CASE
            WHEN UPPER(TRIM(COALESCE(q.vendor_name, ''))) = 'FTL' THEN 'FTL'
            ELSE 'LTL'
        END AS line,
        COALESCE(q.quote_number, q.cost_quote_id::text) AS quote_id,
        q.total AS quote_value,
        q.quote_date,
        q.origin_zipcode AS origin_zip,
        q.destination_zipcode AS destination_zip,
        COALESCE(booked.origin_city, oz.city) AS origin_city,
        COALESCE(booked.origin_state, oz.state) AS origin_state,
        COALESCE(booked.destination_city, dz.city) AS destination_city,
        COALESCE(booked.destination_state, dz.state) AS destination_state,
        q.total_pieces AS pieces,
        q.total_weight AS weight,
        booked.sales_reps AS responsible,
        booked.clients AS client,
        (
            SELECT string_agg(DISTINCT s.bol_number, ', ' ORDER BY s.bol_number)
            FROM primus_shipments s
            WHERE s.cost_quote_id = q.cost_quote_id
              AND NULLIF(TRIM(s.bol_number), '') IS NOT NULL
        ) AS service_number,
        CASE
            WHEN EXISTS (
                SELECT 1
                FROM primus_shipments s
                WHERE s.cost_quote_id = q.cost_quote_id
            ) THEN 'won'
            ELSE 'quoted'
        END AS quote_status
    FROM primus_quotes q
    LEFT JOIN LATERAL (
        SELECT
            string_agg(DISTINCT a.user_name, ', ' ORDER BY a.user_name) AS sales_reps,
            string_agg(DISTINCT a.third_party_name, ', ' ORDER BY a.third_party_name) AS clients,
            (
                SELECT s.shipper_city
                FROM primus_shipments s
                WHERE s.cost_quote_id = q.cost_quote_id
                ORDER BY s.book_date DESC NULLS LAST
                LIMIT 1
            ) AS origin_city,
            (
                SELECT s.shipper_state
                FROM primus_shipments s
                WHERE s.cost_quote_id = q.cost_quote_id
                ORDER BY s.book_date DESC NULLS LAST
                LIMIT 1
            ) AS origin_state,
            (
                SELECT s.consignee_city
                FROM primus_shipments s
                WHERE s.cost_quote_id = q.cost_quote_id
                ORDER BY s.book_date DESC NULLS LAST
                LIMIT 1
            ) AS destination_city,
            (
                SELECT s.consignee_state
                FROM primus_shipments s
                WHERE s.cost_quote_id = q.cost_quote_id
                ORDER BY s.book_date DESC NULLS LAST
                LIMIT 1
            ) AS destination_state
        FROM primus_shipments_analytics a
        WHERE a.cost_quote_id = q.cost_quote_id
    ) booked ON TRUE
    LEFT JOIN zip_ref oz
      ON oz.zip5 = LEFT(REGEXP_REPLACE(COALESCE(q.origin_zipcode, ''), '[^0-9]', '', 'g'), 5)
    LEFT JOIN zip_ref dz
      ON dz.zip5 = LEFT(REGEXP_REPLACE(COALESCE(q.destination_zipcode, ''), '[^0-9]', '', 'g'), 5)
    WHERE q.quote_date >= :date_from
      AND q.quote_date <= :date_to
    """
)

_UNIFIED_QUICKAPP_PAGE_SQL = text(
    """
    SELECT
        'QuickApp' AS data_origin,
        q.service_line,
        q.service_type,
        q.bl,
        COALESCE(
            q.row_payload->>'id_quote',
            q.id::text
        ) AS quote_id,
        COALESCE(
            (q.row_payload->>'quotation_total_invoice_value')::float,
            NULL
        ) AS quote_value,
        q.quote_date,
        q.row_payload->>'stops_text' AS stops_text,
        q.row_payload->>'packages' AS packages,
        COALESCE(
            NULLIF(TRIM(q.row_payload->>'bdm_name'), ''),
            NULLIF(TRIM(q.row_payload->>'who_created_the_quote'), '')
        ) AS responsible,
        COALESCE(
            NULLIF(TRIM(q.row_payload->>'client_company_name'), ''),
            NULLIF(TRIM(q.row_payload->>'client_name'), '')
        ) AS client,
        NULLIF(TRIM(q.row_payload->>'quotation_status'), '') AS quote_status,
        NULLIF(TRIM(q.row_payload->>'reference_order_no'), '') AS order_number
    FROM quickapp_quotes q
    WHERE q.quote_date >= :date_from
      AND q.quote_date <= :date_to
      AND q.quote_date IS NOT NULL
    """
)

# Batch lookup: order number → latest QuickApp service id (avoids per-row LATERAL).
_QUICKAPP_SERVICE_BY_ORDER_SQL = text(
    """
    SELECT DISTINCT ON (order_no)
        order_no,
        service_id
    FROM (
        SELECT
            TRIM(COALESCE(s.row_payload->>'Número de orden', '')) AS order_no,
            NULLIF(TRIM(s.row_payload->>'ID Servicio'), '') AS service_id,
            s.fecha_solicitud
        FROM bi_smart_services_report_all s
        WHERE TRIM(COALESCE(s.row_payload->>'Número de orden', '')) = ANY(:order_nos)
    ) matched
    WHERE order_no <> ''
    ORDER BY order_no, fecha_solicitud DESC NULLS LAST
    """
)


def _format_quote_status(raw: str | None) -> str | None:
    """Normalize API status labels for the unified table (e.g. won → Won)."""
    if raw is None:
        return None
    text_val = str(raw).strip()
    if not text_val:
        return None
    return text_val.replace("_", " ").title()


def _selected_quote_line(mode: str | None) -> str | None:
    """None means ALL; otherwise a Quotes card line (LTL/FTL/DEDICATED/…)."""
    raw = str(mode or "").strip().upper()
    if not raw or raw == "ALL":
        return None
    return raw


def primus_duplicate_fingerprint(row: dict[str, Any]) -> tuple[Any, ...]:
    """
    Fingerprint for Primus quote duplicates.

    Same calendar date, origin/destination ZIP5, pieces, weight, and value
    rounded to the nearest dollar (carrier shopping often differs by cents).
    """
    weight = row.get("weight")
    value = row.get("quoteValue")
    origin_zip = _zip5(row.get("originZip")) or str(row.get("originZip") or "").strip()
    dest_zip = _zip5(row.get("destinationZip")) or str(
        row.get("destinationZip") or ""
    ).strip()
    return (
        str(row.get("quoteDate") or ""),
        origin_zip,
        dest_zip,
        str(row.get("pieces") if row.get("pieces") is not None else "").strip(),
        round(float(weight), 2) if weight is not None else None,
        round(float(value)) if value is not None else None,
    )


def apply_primus_duplicate_status(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Mark Primus duplicates as ``Duplicated``.

    Within each fingerprint group (size ≥ 2), keep one quote:
    prefer a row with Service Numb; otherwise the lowest quote id.
    Non-keepers get status Duplicated and must be excluded from LTL/FTL cards.
    """
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for row in rows:
        if row.get("dataOrigin") != "Primus":
            continue
        groups.setdefault(primus_duplicate_fingerprint(row), []).append(row)

    for group in groups.values():
        if len(group) < 2:
            continue
        ordered = sorted(
            group,
            key=lambda r: (
                0 if str(r.get("serviceNumber") or "").strip() else 1,
                str(r.get("quoteId") or ""),
            ),
        )
        for row in ordered[1:]:
            row["status"] = "Duplicated"
    return rows


def build_transport_quotes_cards(
    *, year: int, month: int, mode: str | None = None
) -> list[dict[str, Any]]:
    """
    Summary cards: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage.

    Each card: main value (USD), quote count, 3-month value trend,
    Avg. Prior Month % vs previous calendar month.

    Primus LTL/FTL exclude ``Duplicated`` quotes (only the keeper of each
    duplicate group is counted — prefer the one with Service Numb).
    """
    y0, m0 = _shift_month(year, month, -2)
    range_from, _ = _month_bounds(y0, m0)
    _, range_to = _month_bounds(year, month)
    months: list[tuple[int, int]] = [
        _shift_month(year, month, -2),
        _shift_month(year, month, -1),
        (year, month),
    ]
    month_starts = [_month_bounds(y, m)[0] for y, m in months]

    primus_by_line: dict[str, dict[date, dict[str, float]]] = {
        "LTL": {},
        "FTL": {},
    }
    qa_by_line: dict[str, dict[date, dict[str, float]]] = {
        BL_DEDICATED: {},
        BL_TRANSFER: {},
        BL_DRAYAGE: {},
    }

    with engine.connect() as conn:
        primus_rows: list[dict[str, Any]] = []
        for row in conn.execute(
            _PRIMUS_CARD_ROWS_SQL, {"range_from": range_from, "range_to": range_to}
        ).mappings():
            quote_date = row["quote_date"]
            if hasattr(quote_date, "isoformat"):
                quote_date = quote_date.isoformat()
            service_number = row["service_number"]
            primus_rows.append(
                {
                    "dataOrigin": "Primus",
                    "line": str(row["line"]),
                    "quoteId": (
                        None if row["quote_id"] is None else str(row["quote_id"])
                    ),
                    "quoteValue": (
                        float(row["quote_value"])
                        if row["quote_value"] is not None
                        else None
                    ),
                    "quoteDate": quote_date,
                    "serviceNumber": (
                        None
                        if service_number is None
                        else str(service_number).strip() or None
                    ),
                    "originZip": _zip5(row["origin_zip"]) or row["origin_zip"],
                    "destinationZip": _zip5(row["destination_zip"])
                    or row["destination_zip"],
                    "pieces": (
                        None if row["pieces"] is None else str(row["pieces"])
                    ),
                    "weight": (
                        float(row["weight"]) if row["weight"] is not None else None
                    ),
                    "_month_start": row["month_start"],
                }
            )

        apply_primus_duplicate_status(primus_rows)
        for row in primus_rows:
            if row.get("status") == "Duplicated":
                continue
            line = str(row["line"])
            ms = row["_month_start"]
            if hasattr(ms, "date"):
                ms = ms.date()
            bucket = primus_by_line.setdefault(line, {})
            cell = bucket.setdefault(ms, {"quote_count": 0.0, "quote_value": 0.0})
            cell["quote_count"] += 1.0
            cell["quote_value"] += float(row.get("quoteValue") or 0.0)

        for row in conn.execute(
            _QUICKAPP_MONTH_ROWS_SQL, {"range_from": range_from, "range_to": range_to}
        ).mappings():
            line = resolve_quickapp_quote_service_line(
                row["service_line"], row["service_type"], row["bl"]
            )
            if line not in qa_by_line:
                continue
            ms = row["month_start"]
            if hasattr(ms, "date"):
                ms = ms.date()
            bucket = qa_by_line[line].setdefault(
                ms, {"quote_count": 0.0, "quote_value": 0.0}
            )
            bucket["quote_count"] += 1.0
            bucket["quote_value"] += float(row["quote_value"] or 0)

    selected = _selected_quote_line(mode)
    card_lines = (
        tuple(line for line in QUOTE_CARD_LINES if line == selected)
        if selected
        else QUOTE_CARD_LINES
    )

    cards: list[dict[str, Any]] = []
    for line in card_lines:
        source = "Primus" if line in {"LTL", "FTL"} else "QuickApp"
        series = primus_by_line if source == "Primus" else qa_by_line
        by_month = series.get(line, {})
        trend = [float(by_month.get(ms, {}).get("quote_value", 0.0)) for ms in month_starts]
        counts = [float(by_month.get(ms, {}).get("quote_count", 0.0)) for ms in month_starts]
        current_value = trend[-1]
        prior_value = trend[-2] if len(trend) >= 2 else 0.0
        cards.append(
            {
                "line": line,
                "source": source,
                "label": line,
                "value": current_value,
                "quoteCount": int(counts[-1]),
                "trend": trend,
                "avgPriorMonthPct": _growth_pct(current_value, prior_value),
            }
        )

    total_quotes = sum(int(c["quoteCount"]) for c in cards)
    total_value = sum(float(c["value"]) for c in cards)
    total_trend = [
        sum(float(c["trend"][i]) for c in cards) for i in range(len(month_starts))
    ]
    total_prior = total_trend[-2] if len(total_trend) >= 2 else 0.0

    share_series = pd.Series(
        {c["line"]: float(c["quoteCount"]) for c in cards},
        dtype=float,
    )
    colors = card_ranking_colors(share_series) if not share_series.empty else {}

    for card in cards:
        count = int(card["quoteCount"])
        card["sharePct"] = (count / total_quotes * 100.0) if total_quotes else 0.0
        card["accentColor"] = colors.get(str(card["line"]), "#FDD402")

    cards.append(
        {
            "line": "TOTAL",
            "source": "All",
            "label": "TOTAL",
            "value": total_value,
            "quoteCount": total_quotes,
            "trend": total_trend,
            "avgPriorMonthPct": _growth_pct(total_value, total_prior),
            "sharePct": 100.0 if total_quotes else 0.0,
            "accentColor": "#FFFFFF",
        }
    )
    return cards


def build_transport_quotes_table(
    *,
    year: int,
    month: int,
    page: int = 1,
    page_size: int = 100,
    mode: str | None = None,
) -> dict[str, Any]:
    """
    Unified quote rows for the selected month: Primus + QuickApp.

    Homologated fields include city/state/zip for origin and destination when
    available (Primus ZIP enriched via shipments + ``public_quote_locations``).
    """
    date_from, date_to = _month_bounds(year, month)
    page = max(1, int(page))
    page_size = min(200, max(1, int(page_size)))
    params = {"date_from": date_from, "date_to": date_to}

    rows: list[dict[str, Any]] = []
    with engine.connect() as conn:
        for row in conn.execute(_UNIFIED_PRIMUS_PAGE_SQL, params).mappings():
            origin_zip = row["origin_zip"]
            dest_zip = row["destination_zip"]
            rows.append(
                {
                    "dataOrigin": "Primus",
                    "line": str(row["line"]),
                    "quoteId": None if row["quote_id"] is None else str(row["quote_id"]),
                    "quoteValue": (
                        float(row["quote_value"]) if row["quote_value"] is not None else None
                    ),
                    "quoteDate": (
                        row["quote_date"].isoformat()
                        if hasattr(row["quote_date"], "isoformat")
                        else row["quote_date"]
                    ),
                    "status": _format_quote_status(row["quote_status"]),
                    "serviceNumber": (
                        None
                        if row["service_number"] is None
                        else str(row["service_number"]).strip() or None
                    ),
                    "originCity": row["origin_city"],
                    "originState": row["origin_state"],
                    "originZip": _zip5(origin_zip) or origin_zip,
                    "destinationCity": row["destination_city"],
                    "destinationState": row["destination_state"],
                    "destinationZip": _zip5(dest_zip) or dest_zip,
                    # Backward-compatible display aliases (city preferred).
                    "origin": row["origin_city"] or origin_zip,
                    "destination": row["destination_city"] or dest_zip,
                    "pieces": None if row["pieces"] is None else str(row["pieces"]),
                    "weight": float(row["weight"]) if row["weight"] is not None else None,
                    "responsible": row["responsible"],
                    "client": row["client"],
                }
            )

        apply_primus_duplicate_status(rows)

        quickapp_raw: list[dict[str, Any]] = []
        order_nos: list[str] = []
        for row in conn.execute(_UNIFIED_QUICKAPP_PAGE_SQL, params).mappings():
            line = resolve_quickapp_quote_service_line(
                row["service_line"], row["service_type"], row["bl"]
            )
            if line is None:
                continue
            order_no = row["order_number"]
            if order_no:
                order_nos.append(str(order_no))
            quickapp_raw.append({**dict(row), "line": line, "order_number": order_no})

        service_by_order: dict[str, str] = {}
        if order_nos:
            unique_orders = sorted(set(order_nos))
            for svc_row in conn.execute(
                _QUICKAPP_SERVICE_BY_ORDER_SQL, {"order_nos": unique_orders}
            ).mappings():
                oid = svc_row["order_no"]
                sid = svc_row["service_id"]
                if oid and sid:
                    service_by_order[str(oid)] = str(sid)

        for row in quickapp_raw:
            origin, destination = _parse_stop_locations(row["stops_text"])
            pieces, weight = _parse_packages(row["packages"])
            order_no = row.get("order_number")
            service_number = None
            if order_no:
                service_number = service_by_order.get(str(order_no)) or str(order_no)
            rows.append(
                {
                    "dataOrigin": "QuickApp",
                    "line": row["line"],
                    "quoteId": None if row["quote_id"] is None else str(row["quote_id"]),
                    "quoteValue": (
                        float(row["quote_value"]) if row["quote_value"] is not None else None
                    ),
                    "quoteDate": (
                        row["quote_date"].isoformat()
                        if hasattr(row["quote_date"], "isoformat")
                        else row["quote_date"]
                    ),
                    "status": _format_quote_status(row["quote_status"]),
                    "serviceNumber": service_number,
                    "originCity": origin["city"],
                    "originState": origin["state"],
                    "originZip": origin["zip"],
                    "destinationCity": destination["city"],
                    "destinationState": destination["state"],
                    "destinationZip": destination["zip"],
                    "origin": origin["city"],
                    "destination": destination["city"],
                    "pieces": pieces,
                    "weight": weight,
                    "responsible": row["responsible"],
                    "client": row["client"],
                }
            )

    rows.sort(
        key=lambda r: (
            r.get("quoteDate") or "",
            r.get("dataOrigin") or "",
            r.get("quoteId") or "",
        )
    )
    selected = _selected_quote_line(mode)
    if selected:
        rows = [row for row in rows if str(row.get("line") or "") == selected]
    total = len(rows)
    offset = (page - 1) * page_size
    page_rows = rows[offset : offset + page_size]
    return {
        "rows": page_rows,
        "year": year,
        "month": month,
        "page": page,
        "pageSize": page_size,
        "totalRows": total,
        "totalPages": max(1, (total + page_size - 1) // page_size) if total else 0,
    }


def build_quotes_last_sync() -> dict[str, str | None]:
    with engine.connect() as conn:
        row = conn.execute(_LAST_SYNC_SQL).mappings().one()
    return {
        "primus": _iso_ts(row["primus_synced_at"]),
        "quickApp": _iso_ts(row["quickapp_synced_at"]),
    }


def build_transport_quotes_panel(
    *,
    year: int,
    month: int,
    page: int = 1,
    page_size: int = 100,
    mode: str | None = None,
) -> dict[str, Any]:
    return {
        "cards": build_transport_quotes_cards(year=year, month=month, mode=mode),
        "table": build_transport_quotes_table(
            year=year, month=month, page=page, page_size=page_size, mode=mode
        ),
        "lastSync": build_quotes_last_sync(),
        "year": year,
        "month": month,
    }
