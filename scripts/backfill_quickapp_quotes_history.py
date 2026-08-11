"""
One-time backfill of quickapp_quotes from BI Smart historical months.

After running this script, the daily scheduler / sync_bi_smart_quotations.py
continues refreshing only the current calendar month.

Examples:
  python scripts/backfill_quickapp_quotes_history.py --auto-range
  python scripts/backfill_quickapp_quotes_history.py --from 2024-01 --to 2026-05
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
except ImportError:
    pass

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from services.bi_smart_config import get_bi_smart_database_url, require_bi_smart_database_url
from services.database import engine
from services.etl.sync_quickapp_quotes import run_sync
from services.finance_quickapp_quotes import (
    FLORIDA_LOCAL_INLAND_FREIGHT,
    INTERSTATE_DRAYAGE_SERVICE_TYPE,
    INTERSTATE_INLAND_FREIGHT,
)
from services.secrets_env import get_database_url


def _conn_label(url: str) -> str:
    parsed = make_url(url)
    user = parsed.username or "?"
    host = parsed.host or "?"
    port = parsed.port or "?"
    db = parsed.database or "?"
    return f"{user}@{host}:{port}/{db}"


def _parse_ym(value: str) -> tuple[int, int]:
    parts = value.strip().split("-", 1)
    if len(parts) != 2:
        raise ValueError(f"Expected YYYY-MM, got: {value!r}")
    year = int(parts[0])
    month = int(parts[1])
    if month < 1 or month > 12:
        raise ValueError(f"Month must be 1-12, got: {month}")
    return year, month


def _format_ym(year: int, month: int) -> str:
    return f"{year}-{month:02d}"


def _iter_months(start: tuple[int, int], end: tuple[int, int]):
    year, month = start
    end_year, end_month = end
    while (year, month) <= (end_year, end_month):
        yield year, month
        month += 1
        if month > 12:
            month = 1
            year += 1


def _previous_month(today: date | None = None) -> tuple[int, int]:
    today = today or date.today()
    if today.month == 1:
        return today.year - 1, 12
    return today.year, today.month - 1


def _resolve_source_table(conn) -> tuple[str, str]:
    from services.etl.sync_quickapp_quotes import _resolve_source_table

    return _resolve_source_table(conn)


def _detect_source_range() -> tuple[tuple[int, int], tuple[int, int]]:
    source_url = require_bi_smart_database_url()
    source_engine = create_engine(source_url, pool_pre_ping=True)
    bounds_sql = text(
        """
        SELECT
            MIN(s.quote_date)::date AS min_date,
            MAX(s.quote_date)::date AS max_date
        FROM "{schema_name}"."{table_name}" AS s
        WHERE (
            s.service_line = :florida_line
            OR (
                s.service_line = :interstate_line
                AND s.service_type = :interstate_service_type
            )
        )
          AND s.quote_date IS NOT NULL
        """
    )
    try:
        with source_engine.connect() as conn:
            schema_name, table_name = _resolve_source_table(conn)
            from services.secrets_env import sanitize_bi_smart_source_relation

            schema_name, table_name = sanitize_bi_smart_source_relation(schema_name, table_name)
            query = text(
                bounds_sql.text.format(schema_name=schema_name, table_name=table_name)
            ).bindparams(
                florida_line=FLORIDA_LOCAL_INLAND_FREIGHT,
                interstate_line=INTERSTATE_INLAND_FREIGHT,
                interstate_service_type=INTERSTATE_DRAYAGE_SERVICE_TYPE,
            )
            row = conn.execute(query).mappings().first()
    except OperationalError as exc:
        raise RuntimeError(
            "No se pudo conectar a BI Smart para detectar el rango histórico."
        ) from exc

    if row is None or row["min_date"] is None or row["max_date"] is None:
        raise RuntimeError(
            "No hay filas con quote_date en quotations_report_all para los filtros QuickApp."
        )

    min_date = row["min_date"]
    max_date = row["max_date"]
    return (min_date.year, min_date.month), (max_date.year, max_date.month)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill quickapp_quotes from BI Smart (one-time historical load)."
    )
    parser.add_argument(
        "--from",
        dest="from_ym",
        metavar="YYYY-MM",
        help="First month to sync (inclusive).",
    )
    parser.add_argument(
        "--to",
        dest="to_ym",
        metavar="YYYY-MM",
        help="Last month to sync (inclusive).",
    )
    parser.add_argument(
        "--auto-range",
        action="store_true",
        help="Detect min/max quote_date from BI Smart (with QuickApp filters).",
    )
    parser.add_argument(
        "--include-current",
        action="store_true",
        help="Include the current calendar month (default: stop at previous month).",
    )
    parser.add_argument(
        "--continue-on-error",
        action="store_true",
        help="Keep syncing later months if one month fails.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print months that would be synced without writing to the database.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    dest_url = get_database_url()
    if not dest_url:
        print("DATABASE_URL is not set. Add it to .env.")
        return 1

    source_url = get_bi_smart_database_url()
    if not source_url:
        print(
            "BI Smart connection is not configured. Set BI_SMART_DATABASE_URL or "
            "BI_SMART_DB_HOST/USER/PASSWORD/NAME/PORT in .env."
        )
        return 1

    try:
        if args.auto_range:
            start, end = _detect_source_range()
        else:
            if not args.from_ym or not args.to_ym:
                parser.error("Provide --from and --to, or use --auto-range.")
            start = _parse_ym(args.from_ym)
            end = _parse_ym(args.to_ym)
    except ValueError as exc:
        print(f"Invalid date argument: {exc}")
        return 1
    except RuntimeError as exc:
        print(f"Error: {exc}")
        return 1

    if start > end:
        print(f"Invalid range: {_format_ym(*start)} is after {_format_ym(*end)}.")
        return 1

    if not args.include_current:
        prev_year, prev_month = _previous_month()
        cap = (prev_year, prev_month)
        if end > cap:
            end = cap

    if start > end:
        print(
            "Nothing to backfill: range is empty after excluding the current month. "
            "Use --include-current to sync the current month too."
        )
        return 0

    months = list(_iter_months(start, end))
    print("QuickApp quotes historical backfill")
    print(f"  Source (BI Smart): {_conn_label(source_url)}")
    print(f"  Target (project):  {_conn_label(dest_url)}")
    print(f"  Range: {_format_ym(*start)} .. {_format_ym(*end)} ({len(months)} month(s))")
    print(
        "  Filter: FLORIDA LOCAL INLAND FREIGHT (all); "
        "INTERSTATE INLAND FREIGHT with service_type = DRAYAGE."
    )
    if args.dry_run:
        print("\nDry run — months to sync:")
        for year, month in months:
            print(f"  {_format_ym(year, month)}")
        return 0

    print()
    total_rows = 0
    failures: list[str] = []

    for index, (year, month) in enumerate(months, start=1):
        label = _format_ym(year, month)
        print(f"[{index}/{len(months)}] Syncing {label}...")
        try:
            rows = run_sync(year=year, month=month, triggered_by="backfill")
            total_rows += rows
            print(f"  -> {rows:,} row(s)")
        except Exception as exc:
            message = f"{label}: {exc}"
            failures.append(message)
            print(f"  !! FAILED: {exc}")
            if not args.continue_on_error:
                print("\nBackfill aborted. Use --continue-on-error to skip failed months.")
                return 1

    with engine.connect() as conn:
        total_in_table = conn.execute(text("SELECT COUNT(*) FROM quickapp_quotes")).scalar()
        by_period = conn.execute(
            text(
                """
                SELECT year, month, COUNT(*) AS row_count
                FROM quickapp_quotes
                GROUP BY year, month
                ORDER BY year, month
                """
            )
        ).mappings().all()

    print()
    print(f"Backfill complete: {total_rows:,} row(s) loaded across {len(months)} month(s).")
    print(f"Rows in quickapp_quotes now: {int(total_in_table or 0):,}")
    if by_period:
        print("Rows by period:")
        for row in by_period:
            print(
                f"  {_format_ym(int(row['year']), int(row['month']))}: "
                f"{int(row['row_count']):,}"
            )
    if failures:
        print(f"\n{len(failures)} month(s) failed:")
        for item in failures:
            print(f"  - {item}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
