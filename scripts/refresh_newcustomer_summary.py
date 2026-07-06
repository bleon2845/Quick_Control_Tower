"""Rebuild quickbooks_newcustomer_summary_by_bdm from quickbooks_newcustomer_by_bdm."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import create_engine, text

from services.finance_quickbooks_newcustomer_summary import (
    refresh_newcustomer_summary_for_periods,
    refresh_newcustomer_summary_from_scratch,
)
from services.secrets_env import get_database_url


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Recalculate quickbooks_newcustomer_summary_by_bdm from "
            "quickbooks_newcustomer_by_bdm (count, amount, and MoM percentages)."
        )
    )
    parser.add_argument(
        "--year",
        type=int,
        help="Only refresh this year (requires --month).",
    )
    parser.add_argument(
        "--month",
        type=int,
        help="Only refresh this month (1-12; requires --year).",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if (args.year is None) ^ (args.month is None):
        print("Use both --year and --month together, or omit both for a full rebuild.")
        return 1
    if args.month is not None and not 1 <= int(args.month) <= 12:
        print("--month must be between 1 and 12.")
        return 1

    url = get_database_url()
    if not url:
        print(
            "DATABASE_URL is not set. Add it to .env "
            "or export the DATABASE_URL environment variable."
        )
        return 1

    try:
        eng = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 30},
        )
        with eng.connect() as conn:
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            detail_rows = conn.execute(
                text("SELECT COUNT(*) FROM quickbooks_newcustomer_by_bdm")
            ).scalar()

        print(f"Connected to PostgreSQL (database={db_name!r}).")
        print(f"quickbooks_newcustomer_by_bdm rows: {int(detail_rows or 0):,}")

        if not detail_rows:
            print(
                "No rows in quickbooks_newcustomer_by_bdm. Refresh that table first "
                "(/platform/finances/settings → Analysis, or python scripts/refresh_quickbooks_analytics.py)."
            )
            return 2

        if args.year is not None and args.month is not None:
            period = (int(args.year), int(args.month))
            print(f"Refreshing summary for {period[0]}-{period[1]:02d}…")
            count = refresh_newcustomer_summary_for_periods(
                frozenset({period}),
                eng=eng,
            )
        else:
            print("Rebuilding quickbooks_newcustomer_summary_by_bdm from scratch…")
            count = refresh_newcustomer_summary_from_scratch(eng=eng)

        with eng.connect() as conn:
            summary_rows = conn.execute(
                text("SELECT COUNT(*) FROM quickbooks_newcustomer_summary_by_bdm")
            ).scalar()

        print(f"Done. Upserted {count:,} row(s); table now has {int(summary_rows or 0):,} rows.")
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
