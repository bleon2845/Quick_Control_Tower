"""CLI: ETL Operational Overview → mintsoft_orders_new (columnas planas)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
except ImportError:
    pass

from sqlalchemy import text

from services.database import engine
from services.etl.sync_mintsoft_orders_new import run_sync
from services.secrets_env import get_database_url


def main() -> int:
    if not get_database_url():
        print("DATABASE_URL is not set.")
        return 1

    try:
        row_count = run_sync(triggered_by="manual")
        with engine.connect() as conn:
            by_client = conn.execute(
                text(
                    """
                    SELECT "CLIENTSHORTNAME", COUNT(*) AS row_count
                    FROM analytics.overview_order_line
                    GROUP BY "CLIENTSHORTNAME"
                    ORDER BY row_count DESC
                    """
                )
            ).mappings().all()

        print(f"\nSaved {row_count:,} row(s).")
        print("\nPor CLIENTSHORTNAME:")
        for row in by_client:
            name = row["CLIENTSHORTNAME"] or "UNKNOWN"
            print(f"  {name}: {int(row['row_count']):,}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
