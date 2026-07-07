"""CLI: ETL Operational Overview → mintsoft_orders_new (OrderDate últimos 15 días)."""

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
            run_id = conn.execute(
                text(
                    """
                    SELECT sync_run_id::text
                    FROM mintsoft_orders_new
                    LIMIT 1
                    """
                )
            ).scalar()
            by_client = conn.execute(
                text(
                    """
                    SELECT client_id, COUNT(*) AS row_count
                    FROM mintsoft_orders_new
                    GROUP BY client_id
                    ORDER BY client_id
                    """
                )
            ).mappings().all()
            by_status = conn.execute(
                text(
                    """
                    SELECT COALESCE(order_status_name, 'UNKNOWN') AS status,
                           COUNT(*) AS row_count
                    FROM mintsoft_orders_new
                    GROUP BY 1
                    ORDER BY row_count DESC
                    """
                )
            ).mappings().all()
            sample_keys = conn.execute(
                text(
                    """
                    SELECT jsonb_object_keys(row_payload) AS key
                    FROM mintsoft_orders_new
                    LIMIT 1
                    """
                )
            ).scalars().all()

        print(f"\nSaved {row_count:,} row(s). sync_run_id={run_id or '?'}")
        print("\nPor cliente:")
        for row in by_client:
            print(f"  client_id {int(row['client_id'])}: {int(row['row_count']):,}")
        print("\nPor estado:")
        for row in by_status:
            print(f"  {row['status']}: {int(row['row_count']):,}")
        if sample_keys:
            print(f"\nEjemplo de campos en row_payload (1 fila): {len(sample_keys)} claves")
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
