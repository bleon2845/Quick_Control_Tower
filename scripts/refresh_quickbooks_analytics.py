"""Rebuild QuickBooks-derived analytics tables from the quickbooks register."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import create_engine, text

from services.finance_analytics_refresh import (
    discover_quickbooks_periods,
    refresh_all_quickbooks_derived_analytics_from_scratch,
)
from services.secrets_env import get_database_url


def main() -> int:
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
            qb_rows = conn.execute(
                text("SELECT COUNT(*) FROM quickbooks")
            ).scalar()
        print(f"Connected to PostgreSQL (database={db_name!r}).")
        print(f"quickbooks rows: {int(qb_rows or 0):,}")

        periods = discover_quickbooks_periods(eng=eng)
        if not periods:
            print(
                "No dated rows in quickbooks. Load historical data first "
                "(/platform/finances/settings → Analysis with Sync full, or direct import)."
            )
            return 2

        print(f"Distinct months in quickbooks: {len(periods):,}")
        print("Rebuilding analytics tables from scratch…")

        def on_progress(message: str) -> None:
            print(f"  {message}")

        counts = refresh_all_quickbooks_derived_analytics_from_scratch(
            eng=eng,
            on_progress=on_progress,
        )
        print("Done.")
        print(f"  quickbooks_analytics: {counts['quickbooks_analytics']:,} rows")
        print(
            f"  quickbooks_customer_analytics: "
            f"{counts['quickbooks_customer_analytics']:,} rows"
        )
        print(
            f"  quickbooks_customer_bl_analytics: "
            f"{counts['quickbooks_customer_bl_analytics']:,} rows"
        )
        print(
            f"  quickbooks_commercial_ytd: {counts['quickbooks_commercial_ytd']:,} rows"
        )
        print(
            f"  quickbooks_newcustomer_by_bdm: "
            f"{counts['quickbooks_newcustomer_by_bdm']:,} rows"
        )
        print(
            f"  quickbooks_newcustomer_summary_by_bdm: "
            f"{counts['quickbooks_newcustomer_summary_by_bdm']:,} rows"
        )
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
