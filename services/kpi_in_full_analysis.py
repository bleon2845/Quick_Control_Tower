"""Outbound DETAIL IN FULL cards, shares, and monthly series."""

from __future__ import annotations

from typing import Any

import pandas as pd

from services.kpi_in_full import (
    BLANK_FILTER,
    canonical_status_label,
    classify_issue_family,
    in_full_order_key,
    is_approved_status,
)
from services.out_analysis import count_in_full_orders, despatched_order_pair_series
from services.outbound_summary_deltas import compute_pct_change, resolve_comparison_context


def _is_all(value: str | None) -> bool:
    return not (value or "").strip() or (value or "").strip().upper() == "ALL"


def _record_key(record: dict[str, Any]) -> tuple[str, str]:
    return in_full_order_key(record.get("customer"), record.get("order_number"))


def _responsible_value(record: dict[str, Any]) -> str:
    return str(record.get("responsible") or "").strip()


def _matches_section_filters(
    record: dict[str, Any],
    *,
    issue_type: str,
    responsible: str,
    status: str,
) -> bool:
    if not _is_all(issue_type):
        actual = str(record.get("issue_type") or "").strip().upper()
        if actual != issue_type.strip().upper():
            return False
    if not _is_all(responsible):
        actual = _responsible_value(record)
        if responsible == BLANK_FILTER:
            if actual:
                return False
        elif actual.upper() != responsible.strip().upper():
            return False
    if not _is_all(status):
        wanted = canonical_status_label(status)
        if canonical_status_label(record.get("status")) != wanted:
            return False
    return True


_DESPATCH_KEEP_COLUMNS = (
    "ORDERNUMBER",
    "CLIENTSHORTNAME",
    "ORDER_STATUS_NAME",
    "ORDERDATE",
    "DESPATCHDATE",
)


def _orders_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    keep = [col for col in _DESPATCH_KEEP_COLUMNS if col in df.columns]
    if "ORDERNUMBER" not in keep:
        return pd.DataFrame()
    return df.loc[:, keep].copy()


def _despatched_frame(df: pd.DataFrame) -> pd.DataFrame:
    work = _orders_frame(df)
    if work.empty or "ORDER_STATUS_NAME" not in work.columns:
        return pd.DataFrame()
    work = work.copy()
    work["ORDER_STATUS_NAME"] = work["ORDER_STATUS_NAME"].astype("string").str.upper().str.strip()
    return work[work["ORDER_STATUS_NAME"] == "DESPATCHED"].copy()


def _keys_from_records(records: list[dict[str, Any]]) -> set[tuple[str, str]]:
    return {key for key in (_record_key(row) for row in records) if key[1]}


def _matched_records(
    records: list[dict[str, Any]],
    orders_df: pd.DataFrame,
    *,
    attach_dates: bool = True,
) -> list[dict[str, Any]]:
    if not records:
        return []
    work = _orders_frame(orders_df)
    if work.empty:
        return []
    pair_keys = despatched_order_pair_series(work, order_column="ORDERNUMBER").tolist()
    present = set(pair_keys)
    dates_by_key: dict[tuple[str, str], tuple[Any, Any]] = {}
    if attach_dates:
        status = (
            work["ORDER_STATUS_NAME"].astype("string").str.upper().str.strip().tolist()
            if "ORDER_STATUS_NAME" in work.columns
            else [""] * len(pair_keys)
        )
        order_dates = work["ORDERDATE"].tolist() if "ORDERDATE" in work.columns else [None] * len(pair_keys)
        despatch_dates = (
            work["DESPATCHDATE"].tolist() if "DESPATCHDATE" in work.columns else [None] * len(pair_keys)
        )
        for key, order_status, order_date, despatch_date in zip(
            pair_keys, status, order_dates, despatch_dates
        ):
            current = dates_by_key.get(key)
            candidate = (order_date, despatch_date)
            if current is None or str(order_status or "") == "DESPATCHED":
                dates_by_key[key] = candidate
    matched: list[dict[str, Any]] = []
    for row in records:
        key = _record_key(row)
        if key not in present:
            continue
        if not attach_dates:
            matched.append(row)
            continue
        enriched = dict(row)
        order_date, despatch_date = dates_by_key.get(key, (None, None))
        if not enriched.get("order_date") and order_date is not None and not pd.isna(order_date):
            enriched["order_date"] = order_date
        if not enriched.get("despatch_date") and despatch_date is not None and not pd.isna(despatch_date):
            enriched["despatch_date"] = despatch_date
        matched.append(enriched)
    return matched


def _family_card(despatched_df: pd.DataFrame, records: list[dict[str, Any]], family: str) -> dict[str, Any]:
    despatched = _despatched_frame(despatched_df)
    total_orders = int(despatched["ORDERNUMBER"].nunique()) if not despatched.empty else 0
    family_records = [row for row in records if classify_issue_family(row.get("issue_type")) == family]
    orders = count_in_full_orders(despatched, in_full_keys=_keys_from_records(family_records))
    pct = round((orders / total_orders) * 100, 1) if total_orders > 0 else 0.0
    return {"orders": orders, "pct": pct, "totalOrders": total_orders}


def _card_delta(current: dict[str, Any], prior: dict[str, Any], comparison_label: str) -> dict[str, Any]:
    current_val = float(current.get("pct") or 0)
    prior_val = float(prior.get("pct") or 0)
    pct_change = compute_pct_change(current_val, prior_val)
    direction = "flat"
    if pct_change is not None and abs(pct_change) >= 1.0:
        direction = "up" if pct_change > 0 else "down"
    sentiment = "neutral"
    if direction != "flat":
        sentiment = "negative" if pct_change and pct_change > 0 else "positive"
    return {
        "pctChange": pct_change,
        "direction": direction,
        "sentiment": sentiment,
        "comparisonLabel": comparison_label,
        "priorValue": prior_val,
        "valueKind": "percent",
        "unit": None,
    }


def _share_rows(records: list[dict[str, Any]], dimension: str) -> list[dict[str, Any]]:
    buckets: dict[str, set[tuple[str, str]]] = {}
    for row in records:
        key = _record_key(row)
        if not key[1]:
            continue
        if dimension == "type":
            name = str(row.get("issue_type") or "").strip() or "(Blank)"
        elif dimension == "responsible":
            name = _responsible_value(row) or "(Blank)"
        else:
            name = canonical_status_label(row.get("status"))
        buckets.setdefault(name, set()).add(key)
    total_orders = len({_record_key(row) for row in records if _record_key(row)[1]})
    rows = []
    for name, keys in buckets.items():
        orders = len(keys)
        pct = round((orders / total_orders) * 100, 1) if total_orders else 0.0
        rows.append({"name": name, "orders": orders, "pct": pct})
    rows.sort(key=lambda item: (-item["orders"], item["name"]))
    return rows


CANONICAL_FILTER_STATUSES = ("Approved", "Denied", "Pending")


def _filter_options(records: list[dict[str, Any]]) -> dict[str, list[str]]:
    types = sorted(
        {
            str(row.get("issue_type") or "").strip()
            for row in records
            if str(row.get("issue_type") or "").strip()
        }
    )
    responsibles: list[str] = []
    seen_resp: set[str] = set()
    has_blank = False
    for row in records:
        value = _responsible_value(row)
        if not value:
            has_blank = True
            continue
        key = value.upper()
        if key not in seen_resp:
            seen_resp.add(key)
            responsibles.append(value)
    responsibles.sort(key=str.lower)
    if has_blank:
        responsibles.append(BLANK_FILTER)
    seen_status: set[str] = set()
    extra_statuses: list[str] = []
    for row in records:
        label = canonical_status_label(row.get("status"))
        if label not in seen_status:
            seen_status.add(label)
            if label not in CANONICAL_FILTER_STATUSES:
                extra_statuses.append(label)
    extra_statuses.sort()
    statuses = [*CANONICAL_FILTER_STATUSES, *extra_statuses]
    return {"types": types, "responsibles": responsibles, "statuses": statuses}


def _status_keys(records: list[dict[str, Any]], status: str) -> set[tuple[str, str]]:
    return _keys_from_records(
        [row for row in records if canonical_status_label(row.get("status")) == status]
    )


def _monthly_series(
    df_monthly: pd.DataFrame,
    *,
    issue_keys: set[tuple[str, str]],
    approved_keys: set[tuple[str, str]],
    denied_keys: set[tuple[str, str]],
    pending_keys: set[tuple[str, str]],
) -> list[dict[str, Any]]:
    despatched = _despatched_frame(df_monthly)
    if despatched.empty or "DESPATCHDATE" not in despatched.columns:
        return []
    work = despatched.copy()
    work["_despatch"] = pd.to_datetime(work["DESPATCHDATE"], errors="coerce")
    work = work.dropna(subset=["_despatch"])
    if work.empty:
        return []
    work["period"] = work["_despatch"].dt.to_period("M")
    rows: list[dict[str, Any]] = []
    for period in sorted(work["period"].dropna().unique()):
        sub = work[work["period"] == period]
        total_orders = int(sub["ORDERNUMBER"].nunique())
        issue_orders = count_in_full_orders(sub, in_full_keys=issue_keys)
        approved_orders = count_in_full_orders(sub, in_full_keys=approved_keys)
        denied_orders = count_in_full_orders(sub, in_full_keys=denied_keys)
        pending_orders = count_in_full_orders(sub, in_full_keys=pending_keys)
        in_full_orders = max(total_orders - approved_orders, 0)
        in_full_pct = round((in_full_orders / total_orders) * 100, 1) if total_orders else 0.0
        rows.append(
            {
                "label": period.to_timestamp().strftime("%b %Y"),
                "issueOrders": issue_orders,
                "approvedOrders": approved_orders,
                "deniedOrders": denied_orders,
                "pendingOrders": pending_orders,
                "inFullOrders": in_full_orders,
                "inFullPct": in_full_pct,
                "totalOrders": total_orders,
            }
        )
    return rows


def _api_detail_row(record: dict[str, Any]) -> dict[str, Any]:
    def _date(value: object) -> str | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        text = str(value)
        return text[:10] if text and text.lower() not in {"nan", "nat", "none"} else None

    qty = record.get("qty")
    cost = record.get("cost")
    qty_value = float(qty) if qty is not None and not pd.isna(qty) else None
    cost_value = float(cost) if cost is not None and not pd.isna(cost) else None
    return {
        "orderNumber": record.get("order_number") or "",
        "sku": record.get("sku") or "",
        "customer": record.get("customer") or "",
        "reportDate": _date(record.get("report_date")),
        "orderDate": _date(record.get("order_date")),
        "despatchDate": _date(record.get("despatch_date")),
        "resolutionDate": _date(record.get("resolution_date")),
        "type": record.get("issue_type") or "",
        "responsible": record.get("responsible") or "",
        "qty": qty_value,
        "cost": cost_value,
        "status": record.get("status") or "",
        "comments": record.get("comments") or "",
    }


def filter_in_full_records(
    records: list[dict[str, Any]],
    *,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
) -> list[dict[str, Any]]:
    return [
        row
        for row in records
        if _matches_section_filters(row, issue_type=issue_type, responsible=responsible, status=status)
    ]


def build_in_full_dashboard(
    *,
    df_complete: pd.DataFrame,
    df_monthly: pd.DataFrame,
    df_raw: pd.DataFrame,
    records: list[dict[str, Any]],
    year: str,
    month: str,
    period: str,
    client: str,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
) -> dict[str, Any]:
    matched = _matched_records(records, df_complete)
    matched_year = _matched_records(records, df_monthly, attach_dates=True)
    filtered = filter_in_full_records(
        matched,
        issue_type=issue_type,
        responsible=responsible,
        status=status,
    )
    approved_keys = _keys_from_records(
        [row for row in matched_year if is_approved_status(row.get("status"))]
    )
    denied_keys = _status_keys(matched_year, "Denied")
    pending_keys = _status_keys(matched_year, "Pending")
    issue_keys = _keys_from_records(matched_year)

    shortage = _family_card(df_complete, filtered, "shortage")
    overage = _family_card(df_complete, filtered, "overage")

    context = resolve_comparison_context(
        df_raw,
        year=year,
        month=month,
        period=period,
        client=client,
    )
    deltas: dict[str, Any] = {}
    if context is not None:
        prior_matched = _matched_records(records, context.df_prior, attach_dates=False)
        prior_filtered = filter_in_full_records(
            prior_matched,
            issue_type=issue_type,
            responsible=responsible,
            status=status,
        )
        prior_shortage = _family_card(context.df_prior, prior_filtered, "shortage")
        prior_overage = _family_card(context.df_prior, prior_filtered, "overage")
        deltas = {
            "shortage_pct": _card_delta(shortage, prior_shortage, context.comparison_label),
            "overage_pct": _card_delta(overage, prior_overage, context.comparison_label),
        }

    return {
        "shortage": shortage,
        "overage": overage,
        "deltas": deltas,
        "monthly": _monthly_series(
            df_monthly,
            issue_keys=issue_keys,
            approved_keys=approved_keys,
            denied_keys=denied_keys,
            pending_keys=pending_keys,
        ),
        "shareByType": _share_rows(filtered, "type"),
        "shareByResponsible": _share_rows(filtered, "responsible"),
        "shareByStatus": _share_rows(filtered, "status"),
        "filterOptions": _filter_options([*matched_year, *records]),
        "rows": [_api_detail_row(row) for row in filtered],
        "yearRows": [_api_detail_row(row) for row in matched_year],
        "totalRows": len(filtered),
    }


def paginate_in_full_detail(
    *,
    df_complete: pd.DataFrame,
    records: list[dict[str, Any]],
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    page = max(1, page)
    page_size = min(max(1, page_size), 500)
    matched = _matched_records(records, df_complete)
    filtered = filter_in_full_records(
        matched,
        issue_type=issue_type,
        responsible=responsible,
        status=status,
    )
    total = len(filtered)
    start = (page - 1) * page_size
    page_rows = filtered[start : start + page_size]
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return {
        "rows": [_api_detail_row(row) for row in page_rows],
        "totalRows": total,
        "page": page,
        "pageSize": page_size,
        "totalPages": total_pages,
    }
