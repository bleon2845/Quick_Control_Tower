"""Phase I warehouse billing: Benecasa receiving from ASN PalletSizes."""

from __future__ import annotations

import calendar
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.modules.finance.api import warehouse_series_fields
from services.database import engine
from services.finance_bl_lines import BL_WH_QUICK, canonical_bl_name
from services.etl.mintsoft_asn_pallets import compute_qty_pallets, parse_pallet_sizes
from services.finance_warehouse_io import coerce_number, month_bounds, round_pallets
from services.finance_warehouse_schema import ensure_warehouse_billing_schema
from services.finance_warehouse_storage import (
    benecasa_non_quarantine_sku_alerts,
    compute_storage_lines,
    ensure_storage_snapshot,
    list_warehouse_billing_clients,
    storage_fees_by_client,
    storage_month_summary,
)
from services.finance_warehouse_outbound import (
    compute_outbound_lines,
    load_outbound_orders_df,
    outbound_fees_by_client,
    outbound_month_summary,
)
from services.finance_warehouse_tariff import (
    load_warehouse_tariff_df,
    receiving_pallet_fee_for_client,
)

PHASE_I_CLIENT = "BENECASA"
PHASE_NOTE = ""

REPORT_COLUMNS: tuple[str, ...] = (
    "Client",
    "ASN",
    "SKU",
    "Description",
    "Qty Booked",
    "PalletSizes",
    "Qty Pallets",
    "Fee",
    "Amount",
    "Booked In Date",
    "Status",
)


def warehouse_billing_visible(business_line: str | None) -> bool:
    key = str(business_line or "All").strip()
    if not key or key.lower() == "all":
        return True
    return canonical_bl_name(key) == BL_WH_QUICK


def _client_filter(client_key: str | None) -> tuple[bool, str]:
    key = str(client_key or "All").strip()
    if not key or key.lower() == "all":
        return True, ""
    return False, key.upper()


def receiving_fees_by_client(tariff_df: pd.DataFrame) -> dict[str, float | None]:
    if tariff_df is None or tariff_df.empty:
        return {}
    fees: dict[str, float | None] = {}
    for client in tariff_df["client_key"].astype(str).str.upper().unique():
        fees[client] = receiving_pallet_fee_for_client(tariff_df, client_key=client)
    return fees


def compute_benecasa_receiving_lines(
    asn_df: pd.DataFrame,
    *,
    fee: float | None = None,
    fees_by_client: dict[str, float | None] | None = None,
) -> pd.DataFrame:
    if asn_df is None or asn_df.empty:
        return pd.DataFrame(
            columns=list(REPORT_COLUMNS) + ["_qty_pallets", "_amount", "highlightMissingPalletSizes"]
        )

    rows: list[dict[str, Any]] = []
    for _, asn in asn_df.iterrows():
        sku = str(asn.get("sku") or "").strip()
        booked = coerce_number(asn.get("quantity_booked")) or 0.0
        pallet_sizes = asn.get("pallet_sizes")
        qty_pallets = round_pallets(asn.get("qty_pallets"))
        if qty_pallets is None:
            qty_pallets = round_pallets(compute_qty_pallets(booked, pallet_sizes))
        units = parse_pallet_sizes(pallet_sizes)
        client_name = str(asn.get("client_shortname") or PHASE_I_CLIENT)
        client_fee = fee
        if fees_by_client is not None:
            client_fee = fees_by_client.get(client_name.strip().upper())

        booked_in = asn.get("booked_in_date")
        booked_label = ""
        if booked_in is not None and not pd.isna(booked_in):
            ts = pd.to_datetime(booked_in, errors="coerce")
            booked_label = "" if pd.isna(ts) else ts.strftime("%Y-%m-%d")

        description = str(asn.get("item_name") or "").strip()
        status = "OK"
        amount: float | None = None
        missing_sizes = units is None or units <= 0
        if not sku:
            status = "MISSING SKU"
        elif missing_sizes:
            status = "MISSING PALLET SIZES"
        elif client_fee is None:
            status = "MISSING TARIFF"
        else:
            amount = round(float(qty_pallets or 0.0) * float(client_fee), 2)

        rows.append(
            {
                "Client": client_name,
                "ASN": str(asn.get("asn_id") or ""),
                "SKU": sku,
                "Description": description,
                "Qty Booked": booked,
                "PalletSizes": pallet_sizes if pallet_sizes is not None and not pd.isna(pallet_sizes) else "",
                "Qty Pallets": qty_pallets,
                "Fee": client_fee,
                "Amount": amount,
                "Booked In Date": booked_label,
                "Status": status,
                "_qty_pallets": qty_pallets or 0.0,
                "_amount": amount or 0.0,
                "highlightMissingPalletSizes": missing_sizes or not sku,
            }
        )
    return pd.DataFrame(rows)


def _load_benecasa_asn_df(
    year: int,
    month: int,
    *,
    through_month: int | None = None,
    client_key: str | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    db = eng or engine
    start, _ = month_bounds(year, month)
    end_month = through_month or month
    _, end = month_bounds(year, end_month)
    all_clients, client = _client_filter(client_key)
    sql = text(
        """
        SELECT
            a.client_shortname,
            a.asn_id,
            a.sku,
            a.quantity_booked,
            a.booked_in_date,
            a.po_reference,
            a.pallet_sizes,
            a.qty_pallets,
            s.item_name
        FROM mintsoft_asn_analytics AS a
        LEFT JOIN mintsoft_asn_list AS s
          ON s.client_id = a.client_id
         AND s.asn_id = a.asn_id
         AND s.asn_item_id = a.asn_item_id
        WHERE a.booked_in_date >= :start_at
          AND a.booked_in_date < :end_at
          AND (
            CAST(:all_clients AS boolean) = true
            OR UPPER(TRIM(COALESCE(a.client_shortname, ''))) = :client
          )
        ORDER BY a.client_shortname, a.booked_in_date, a.asn_id, a.sku
        """
    )
    try:
        with db.connect() as conn:
            return pd.read_sql(
                sql,
                conn,
                params={
                    "start_at": start,
                    "end_at": end,
                    "all_clients": all_clients,
                    "client": client,
                },
            )
    except Exception:
        return pd.DataFrame()


def build_benecasa_receiving_report(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    client_key: str | None = None,
) -> pd.DataFrame:
    ensure_warehouse_billing_schema(eng)
    tariff = load_warehouse_tariff_df(eng=eng)
    asn = _load_benecasa_asn_df(year, month, client_key=client_key, eng=eng)
    return compute_benecasa_receiving_lines(asn, fees_by_client=receiving_fees_by_client(tariff))


def benecasa_receiving_report_for_display(report: pd.DataFrame) -> pd.DataFrame:
    cols = list(REPORT_COLUMNS) + ["highlightMissingPalletSizes"]
    if report.empty:
        return pd.DataFrame(columns=cols)
    display = report.loc[:, [c for c in cols if c in report.columns]].copy()
    display["Qty Booked"] = display["Qty Booked"].map(_fmt_number)
    display["Qty Pallets"] = display["Qty Pallets"].map(_fmt_pallets)
    for col in ("Fee", "Amount"):
        display[col] = display[col].map(_fmt_number)
    return display.fillna("")


def _fmt_number(value: Any) -> str:
    number = coerce_number(value)
    if number is None:
        return ""
    if abs(number - round(number)) < 1e-9:
        return f"{int(round(number)):,}"
    return f"{number:,.4f}".rstrip("0").rstrip(".")


def _fmt_pallets(value: Any) -> str:
    number = round_pallets(value)
    if number is None:
        return ""
    return f"{number:,.1f}"


def _change_pct(current: float, previous: float | None) -> float | None:
    if previous is None:
        return None
    curr = float(current)
    prev = float(previous)
    if abs(prev) < 1e-9:
        if abs(curr) < 1e-9:
            return 0.0
        return 100.0
    return round((curr - prev) / abs(prev) * 100.0, 1)


def _month_amounts(
    receiving: pd.DataFrame,
    storage: pd.DataFrame,
    outbound: pd.DataFrame,
) -> tuple[float, float, float]:
    rec = round(float(receiving["_amount"].sum()) if not receiving.empty else 0.0, 2)
    sto = round(float(storage["_amount"].sum()) if not storage.empty else 0.0, 2)
    out = round(float(outbound["_amount"].sum()) if not outbound.empty else 0.0, 2)
    return rec, sto, out


def _one_month_billed(
    year: int,
    month: int,
    *,
    warehouse_client: str | None,
    eng: Engine | None,
    recv_fees: dict[str, float | None],
    stor_fees: dict[str, float | None],
    out_fees: dict[str, float | None],
) -> tuple[float, float, float]:
    asn = _load_benecasa_asn_df(year, month, client_key=warehouse_client, eng=eng)
    receiving = compute_benecasa_receiving_lines(asn, fees_by_client=recv_fees)
    snapshot, _ = ensure_storage_snapshot(
        year, month, eng=eng, capture_if_missing=False, client_key=warehouse_client
    )
    storage = compute_storage_lines(snapshot, fees_by_client=stor_fees)
    orders = load_outbound_orders_df(year, month, client_key=warehouse_client, eng=eng)
    outbound = compute_outbound_lines(orders, fees_by_client=out_fees)
    return _month_amounts(receiving, storage, outbound)


def _prior_year_tail(
    year: int,
    count: int,
    *,
    warehouse_client: str | None,
    eng: Engine | None,
    recv_fees: dict[str, float | None],
    stor_fees: dict[str, float | None],
    out_fees: dict[str, float | None],
) -> tuple[list[float], list[float], list[float]]:
    recs: list[float] = []
    stos: list[float] = []
    outs: list[float] = []
    start = 13 - int(count)
    for month in range(start, 13):
        rec, sto, out = _one_month_billed(
            year,
            month,
            warehouse_client=warehouse_client,
            eng=eng,
            recv_fees=recv_fees,
            stor_fees=stor_fees,
            out_fees=out_fees,
        )
        recs.append(rec)
        stos.append(sto)
        outs.append(out)
    return recs, stos, outs


def _month_summary(report: pd.DataFrame, *, fee: float | None) -> dict[str, Any]:
    if report.empty:
        return {
            "pallets": 0.0,
            "billed": 0.0,
            "asnLines": 0,
            "missingSkuCount": 0,
            "fee": fee,
        }
    missing = report[report["Status"].isin(["MISSING PALLET SIZES", "MISSING SKU"])]
    return {
        "pallets": round_pallets(float(report["_qty_pallets"].sum())) or 0.0,
        "billed": round(float(report["_amount"].sum()), 2),
        "asnLines": int(len(report)),
        "missingSkuCount": int(missing["SKU"].nunique()) if not missing.empty else 0,
        "fee": fee,
    }


def build_warehouse_billing_payload(
    year: int,
    month: int,
    *,
    business_line: str | None = "All",
    warehouse_client: str | None = "All",
    eng: Engine | None = None,
) -> dict[str, Any]:
    visible = warehouse_billing_visible(business_line)
    ensure_warehouse_billing_schema(eng)
    tariff = load_warehouse_tariff_df(eng=eng)
    recv_fees = receiving_fees_by_client(tariff)
    stor_fees = storage_fees_by_client(tariff)
    out_fees = outbound_fees_by_client(tariff)
    clients = list_warehouse_billing_clients(year, month, eng=eng)
    _, selected_client = _client_filter(warehouse_client)
    display_client = selected_client or "All"
    fee = recv_fees.get(display_client) if selected_client else (next(iter(recv_fees.values()), None) if len(recv_fees) == 1 else None)
    storage_fee = stor_fees.get(display_client) if selected_client else (next(iter(stor_fees.values()), None) if len(stor_fees) == 1 else None)
    outbound_fee = out_fees.get(display_client) if selected_client else (next(iter(out_fees.values()), None) if len(out_fees) == 1 else None)

    months = [calendar.month_abbr[m] for m in range(1, month + 1)]
    billed: list[float] = []
    pallets: list[float] = []
    receiving_billed: list[float] = []
    storage_billed: list[float] = []
    outbound_billed: list[float] = []
    receiving_pallets: list[float] = []
    storage_pallets: list[float] = []
    outbound_pallets: list[float] = []
    ytd_asn = _load_benecasa_asn_df(
        year, 1, through_month=month, client_key=warehouse_client, eng=eng
    )
    if ytd_asn.empty:
        ytd_asn = pd.DataFrame(
            columns=[
                "client_shortname",
                "asn_id",
                "sku",
                "quantity_booked",
                "booked_in_date",
                "po_reference",
                "pallet_sizes",
                "qty_pallets",
                "item_name",
                "_booked_month",
            ]
        )
    else:
        ytd_asn = ytd_asn.copy()
        ytd_asn["_booked_month"] = pd.to_datetime(ytd_asn["booked_in_date"], errors="coerce").dt.month

    ytd_orders = load_outbound_orders_df(
        year, 1, through_month=month, client_key=warehouse_client, eng=eng
    )
    if ytd_orders.empty:
        ytd_orders = pd.DataFrame(columns=["client_shortname", "despatch_date", "_despatch_month"])
    else:
        ytd_orders = ytd_orders.copy()
        ytd_orders["_despatch_month"] = pd.to_datetime(
            ytd_orders["despatch_date"], errors="coerce"
        ).dt.month

    month_report = pd.DataFrame()
    month_storage = pd.DataFrame()
    month_outbound = pd.DataFrame()
    month_snapshot = pd.DataFrame()
    storage_captured: str | None = None
    for m in range(1, month + 1):
        asn = ytd_asn[ytd_asn["_booked_month"] == m].drop(columns=["_booked_month"], errors="ignore")
        report = compute_benecasa_receiving_lines(asn, fees_by_client=recv_fees)
        snapshot, captured = ensure_storage_snapshot(
            year, m, eng=eng, capture_if_missing=False, client_key=warehouse_client
        )
        storage_report = compute_storage_lines(snapshot, fees_by_client=stor_fees)
        orders = ytd_orders[ytd_orders["_despatch_month"] == m].drop(
            columns=["_despatch_month"], errors="ignore"
        )
        outbound_report = compute_outbound_lines(orders, fees_by_client=out_fees)
        if m == month:
            month_report = report
            month_storage = storage_report
            month_outbound = outbound_report
            month_snapshot = snapshot
            storage_captured = captured
        rec_amt = round(float(report["_amount"].sum()) if not report.empty else 0.0, 2)
        rec_pal = round_pallets(float(report["_qty_pallets"].sum()) if not report.empty else 0.0) or 0.0
        sto_amt = round(float(storage_report["_amount"].sum()) if not storage_report.empty else 0.0, 2)
        sto_pal = round_pallets(float(storage_report["_qty_pallets"].sum()) if not storage_report.empty else 0.0) or 0.0
        out_amt = round(float(outbound_report["_amount"].sum()) if not outbound_report.empty else 0.0, 2)
        out_pal = round_pallets(float(outbound_report["_qty_pallets"].sum()) if not outbound_report.empty else 0.0) or 0.0
        receiving_billed.append(rec_amt)
        receiving_pallets.append(rec_pal)
        storage_billed.append(sto_amt)
        storage_pallets.append(sto_pal)
        outbound_billed.append(out_amt)
        outbound_pallets.append(out_pal)
        billed.append(round(rec_amt + sto_amt + out_amt, 2))
        pallets.append(round_pallets(rec_pal + sto_pal + out_pal) or 0.0)

    receiving_month = _month_summary(month_report, fee=fee)
    storage_month = storage_month_summary(month_storage, fee=storage_fee)
    outbound_month = outbound_month_summary(month_outbound, fee=outbound_fee)
    if month > 1:
        prev_rec, prev_sto, prev_out = (
            receiving_billed[month - 2],
            storage_billed[month - 2],
            outbound_billed[month - 2],
        )
    else:
        prev_asn = _load_benecasa_asn_df(
            year - 1, 12, client_key=warehouse_client, eng=eng
        )
        prev_recv_report = compute_benecasa_receiving_lines(prev_asn, fees_by_client=recv_fees)
        prev_snapshot, _ = ensure_storage_snapshot(
            year - 1, 12, eng=eng, capture_if_missing=False, client_key=warehouse_client
        )
        prev_storage_report = compute_storage_lines(prev_snapshot, fees_by_client=stor_fees)
        prev_orders = load_outbound_orders_df(
            year - 1, 12, client_key=warehouse_client, eng=eng
        )
        prev_outbound_report = compute_outbound_lines(prev_orders, fees_by_client=out_fees)
        prev_rec, prev_sto, prev_out = _month_amounts(
            prev_recv_report, prev_storage_report, prev_outbound_report
        )
    need = max(0, 6 - month)
    if need:
        prior_rec, prior_sto, prior_out = _prior_year_tail(
            year - 1,
            need,
            warehouse_client=warehouse_client,
            eng=eng,
            recv_fees=recv_fees,
            stor_fees=stor_fees,
            out_fees=out_fees,
        )
        receiving_trend = (prior_rec + receiving_billed)[-6:]
        storage_trend = (prior_sto + storage_billed)[-6:]
        outbound_trend = (prior_out + outbound_billed)[-6:]
    else:
        receiving_trend = receiving_billed[-6:]
        storage_trend = storage_billed[-6:]
        outbound_trend = outbound_billed[-6:]
    if selected_client and selected_client != PHASE_I_CLIENT:
        alert_snapshot, _ = ensure_storage_snapshot(
            year,
            month,
            eng=eng,
            capture_if_missing=False,
            client_key=PHASE_I_CLIENT,
        )
    else:
        alert_snapshot = month_snapshot
    sku_location_alerts = benecasa_non_quarantine_sku_alerts(alert_snapshot)
    receiving_change = _change_pct(receiving_month["billed"], prev_rec)
    storage_change = _change_pct(storage_month["billed"], prev_sto)
    outbound_change = _change_pct(outbound_month["billed"], prev_out)
    return {
        "visible": visible,
        "phase": "I",
        "client": display_client,
        "clients": clients,
        "phaseNote": "",
        "tariffLoaded": not tariff.empty,
        "skuLocationAlerts": sku_location_alerts,
        "month": {
            **receiving_month,
            "receivingPallets": receiving_month["pallets"],
            "receivingBilled": receiving_month["billed"],
            "receivingFee": fee,
            "storagePallets": storage_month["pallets"],
            "storageBilled": storage_month["billed"],
            "locationLines": storage_month["locationLines"],
            "storageMissingSkuCount": storage_month["missingSkuCount"],
            "storageFee": storage_fee,
            "storageCapturedAt": storage_captured,
            "outboundPallets": outbound_month["pallets"],
            "outboundBilled": outbound_month["billed"],
            "orderLines": outbound_month["orderLines"],
            "outboundMissingParcelCount": outbound_month["missingParcelCount"],
            "outboundFee": outbound_fee,
            "receivingChangePct": receiving_change,
            "storageChangePct": storage_change,
            "outboundChangePct": outbound_change,
            "receivingTrend": receiving_trend,
            "storageTrend": storage_trend,
            "outboundTrend": outbound_trend,
            **warehouse_series_fields(
                receiving_change_pct=receiving_change,
                storage_change_pct=storage_change,
                outbound_change_pct=outbound_change,
                receiving_trend=receiving_trend,
                storage_trend=storage_trend,
                outbound_trend=outbound_trend,
            ),
            "asnRows": receiving_month["asnLines"],
            "storageRows": storage_month["locationLines"],
            "outboundRows": outbound_month["orderLines"],
        },
        "ytdMonthly": {
            "months": months,
            "billed": billed,
            "pallets": pallets,
            "receivingBilled": receiving_billed,
            "storageBilled": storage_billed,
            "outboundBilled": outbound_billed,
            "receivingPallets": receiving_pallets,
            "storagePallets": storage_pallets,
            "outboundPallets": outbound_pallets,
        },
    }

