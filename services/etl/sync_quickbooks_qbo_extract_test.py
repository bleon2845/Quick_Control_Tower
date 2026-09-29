"""
Extrae Profit and Loss de QuickBooks Online → ``quickbooks_qbo_extract_test``.

No modifica Finance / Settings ni la tabla ``quickbooks``.

Ejecución:
  python -m services.etl.sync_quickbooks_qbo_extract_test
  python -m services.etl.sync_quickbooks_qbo_extract_test --start 2026-01-01 --end 2026-01-31
  python -m services.etl.sync_quickbooks_qbo_extract_test --report ProfitAndLossDetail
  python -m services.etl.sync_quickbooks_qbo_extract_test --company blue_jay
"""

from __future__ import annotations

import argparse
import time
from calendar import monthrange
from datetime import date
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv

    try:
        load_dotenv(_PROJECT_ROOT / ".env")
    except UnicodeDecodeError:
        load_dotenv(_PROJECT_ROOT / ".env", encoding="cp1252")
except ImportError:
    pass

from sqlalchemy import text

from services.api.quickbooks_reports import fetch_quickbooks_report
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.etl.schema_bootstrap import ensure_quickbooks_qbo_extract_test_schema
from services.etl.sync_run_log import PIPELINE_QUICKBOOKS_QBO_EXTRACT_TEST, register_etl_sync
from services.finance_quickbooks_qbo_mapper import flatten_quickbooks_report
from services.quickbooks_config import (
    REPORT_PROFIT_AND_LOSS,
    SUPPORTED_REPORTS,
    QuickbooksCompany,
    QuickbooksSettings,
    load_quickbooks_settings,
    resolve_companies,
)

_INSERT_SQL = text(
    """
    INSERT INTO quickbooks_qbo_extract_test (
        entity, realm_id, report_name, start_date, end_date, row_type,
        account, txn_date, transaction_type, num, name, memo_description,
        split, period_label, amount, balance, qbo_txn_id, raw_row, extracted_at
    )
    VALUES (
        :entity, :realm_id, :report_name, :start_date, :end_date, :row_type,
        :account, :txn_date, :transaction_type, :num, :name, :memo_description,
        :split, :period_label, :amount, :balance, :qbo_txn_id,
        CAST(:raw_row AS jsonb), now()
    )
    """
)

_DELETE_SQL = text(
    """
    DELETE FROM quickbooks_qbo_extract_test
    WHERE entity = :entity
      AND report_name = :report_name
      AND start_date = :start_date
      AND end_date = :end_date
    """
)


def _current_month_range(today: date | None = None) -> tuple[date, date]:
    day = today or date.today()
    return date(day.year, day.month, 1), day


def _parse_iso_date(value: str, *, flag: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{flag} debe ser YYYY-MM-DD.") from exc


def _row_params(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "entity": row.get("entity"),
        "realm_id": row.get("realm_id"),
        "report_name": row.get("report_name"),
        "start_date": row.get("start_date"),
        "end_date": row.get("end_date"),
        "row_type": row.get("row_type"),
        "account": row.get("account"),
        "txn_date": row.get("txn_date"),
        "transaction_type": row.get("transaction_type"),
        "num": row.get("num"),
        "name": row.get("name"),
        "memo_description": row.get("memo_description"),
        "split": row.get("split"),
        "period_label": row.get("period_label"),
        "amount": row.get("amount"),
        "balance": row.get("balance"),
        "qbo_txn_id": row.get("qbo_txn_id"),
        "raw_row": dumps_jsonb(row.get("raw_row") or {}),
    }


def replace_extract_rows(
    rows: list[dict[str, Any]],
    *,
    entity: str,
    report_name: str,
    start_date: date,
    end_date: date,
) -> int:
    records = [_row_params(row) for row in rows]
    from services.finance_analytics_persist import bulk_execute_records

    with engine.begin() as conn:
        conn.execute(
            _DELETE_SQL,
            {
                "entity": entity,
                "report_name": report_name,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
        if records:
            bulk_execute_records(conn, _INSERT_SQL, records, batch_size=200)
    return len(records)


def extract_company_report(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
    *,
    report_name: str,
    start_date: date,
    end_date: date,
) -> int:
    print(f"  -> {company.entity} ({report_name} {start_date} -> {end_date})")
    payload = fetch_quickbooks_report(
        settings,
        company,
        report_name=report_name,
        start_date=start_date,
        end_date=end_date,
    )
    rows = flatten_quickbooks_report(
        payload,
        entity=company.entity,
        realm_id=company.realm_id,
        report_name=report_name,
        start_date=start_date,
        end_date=end_date,
    )
    inserted = replace_extract_rows(
        rows,
        entity=company.entity,
        report_name=report_name,
        start_date=start_date,
        end_date=end_date,
    )
    print(f"    filas: {inserted:,}")
    return inserted


def run_sync(
    *,
    report_name: str = REPORT_PROFIT_AND_LOSS,
    start_date: date | None = None,
    end_date: date | None = None,
    company_key: str | None = None,
    triggered_by: str = "manual",
) -> int:
    if report_name not in SUPPORTED_REPORTS:
        raise ValueError(
            f"Reporte no soportado: {report_name}. "
            f"Usa: {', '.join(sorted(SUPPORTED_REPORTS))}."
        )
    if start_date is None or end_date is None:
        start_date, end_date = _current_month_range()
    if end_date < start_date:
        raise ValueError("end_date no puede ser anterior a start_date.")

    settings = load_quickbooks_settings()
    companies = resolve_companies(settings, company_key)
    ensure_quickbooks_qbo_extract_test_schema(engine)

    print(
        f"\nQBO extract test - env={settings.environment} "
        f"report={report_name} {start_date} -> {end_date}\n"
    )
    t0 = time.perf_counter()
    total = 0
    try:
        for company in companies:
            total += extract_company_report(
                settings,
                company,
                report_name=report_name,
                start_date=start_date,
                end_date=end_date,
            )
        register_etl_sync(
            PIPELINE_QUICKBOOKS_QBO_EXTRACT_TEST,
            status="success",
            rows_upserted=total,
            triggered_by=triggered_by,
        )
        print(
            f"\nSYNC QBO EXTRACT TEST OK - filas={total:,}; "
            f"total {time.perf_counter() - t0:.1f}s\n"
        )
        return total
    except Exception as exc:
        register_etl_sync(
            PIPELINE_QUICKBOOKS_QBO_EXTRACT_TEST,
            status="error",
            error_message=str(exc),
            triggered_by=triggered_by,
        )
        raise


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extrae Profit and Loss de QuickBooks Online a tabla de prueba."
    )
    parser.add_argument(
        "--report",
        default=REPORT_PROFIT_AND_LOSS,
        choices=sorted(SUPPORTED_REPORTS),
        help="ProfitAndLoss (by month, default) o ProfitAndLossDetail.",
    )
    parser.add_argument("--start", help="Fecha inicio YYYY-MM-DD (default: primer día del mes).")
    parser.add_argument("--end", help="Fecha fin YYYY-MM-DD (default: hoy).")
    parser.add_argument(
        "--company",
        choices=("blue_jay", "quick_logistics"),
        help="Una sola compañía. Default: todas las configuradas.",
    )
    parser.add_argument(
        "--full-month",
        action="store_true",
        help="Usa el mes calendario completo de --start (o del mes actual).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    start_date = _parse_iso_date(args.start, flag="--start") if args.start else None
    end_date = _parse_iso_date(args.end, flag="--end") if args.end else None
    if args.full_month:
        anchor = start_date or date.today()
        start_date = date(anchor.year, anchor.month, 1)
        last_day = monthrange(anchor.year, anchor.month)[1]
        end_date = date(anchor.year, anchor.month, last_day)
    run_sync(
        report_name=args.report,
        start_date=start_date,
        end_date=end_date,
        company_key=args.company,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
