"""Backfill Primus ``user_name`` from salesRep + normalize login-style names."""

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
from services.etl.primus_sales_rep import normalize_sales_rep_display_name, resolve_sales_rep_name
from services.etl.primus_shipments_analytics_transform import refresh_all_primus_shipments_analytics

_TABLES = (
    "staging.primus_shipment",
    "analytics.shipment_open",
    "analytics.shipment_closed",
    "raw.primus_api_extract",
)

_SELECT_SQL = text(
    """
    SELECT bol_id, user_name, payload
    FROM {table}
    """
)

_UPDATE_SQL = text(
    """
    UPDATE {table}
    SET user_name = :user_name
    WHERE bol_id = :bol_id
    """
)


def _backfill_table(table: str) -> tuple[int, int]:
    select_sql = text(f"SELECT bol_id, user_name, payload FROM {table}")
    update_sql = text(f"UPDATE {table} SET user_name = :user_name WHERE bol_id = :bol_id")
    updated = 0
    scanned = 0
    with engine.begin() as conn:
        rows = conn.execute(select_sql).mappings().all()
        for row in rows:
            scanned += 1
            payload = row.get("payload")
            payload_dict = payload if isinstance(payload, dict) else {}
            resolved = resolve_sales_rep_name(
                payload_dict if payload_dict else None,
                fallback=row.get("user_name"),
            )
            if not resolved:
                resolved = normalize_sales_rep_display_name(row.get("user_name"))
            current = (row.get("user_name") or "").strip()
            if resolved and resolved != current:
                conn.execute(
                    update_sql,
                    {"bol_id": row["bol_id"], "user_name": resolved},
                )
                updated += 1
    return scanned, updated


def main() -> int:
    print("Backfill + normalize Primus user_name (Sales Rep)")
    for table in _TABLES:
        scanned, updated = _backfill_table(table)
        print(f"  {table}: scanned {scanned:,}, updated {updated:,}")

    print("Refreshing primus_shipments_analytics...")
    n = refresh_all_primus_shipments_analytics()
    print(f"  analytics refreshed: {n:,} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
