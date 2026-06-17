"""Sync BI Smart services into bi_smart_services_report_all (same job as the 05:00 ETL)."""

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
from sqlalchemy.engine import make_url

from services.bi_smart_config import get_bi_smart_database_url
from services.database import engine
from services.etl.sync_services_report_all import run_sync
from services.secrets_env import get_database_url


def _conn_label(url: str) -> str:
    parsed = make_url(url)
    user = parsed.username or "?"
    host = parsed.host or "?"
    port = parsed.port or "?"
    db = parsed.database or "?"
    return f"{user}@{host}:{port}/{db}"


def main() -> int:
    dest_url = get_database_url()
    if not dest_url:
        print(
            "DATABASE_URL is not set. Add it to .env or .streamlit/secrets.toml."
        )
        return 1

    source_url = get_bi_smart_database_url()
    if not source_url:
        print(
            "BI Smart connection is not configured. Set BI_SMART_DATABASE_URL or "
            "BI_SMART_DB_HOST/USER/PASSWORD/NAME/PORT in .env."
        )
        return 1

    print("BI Smart services sync")
    print(f"  Source (BI Smart): {_conn_label(source_url)}")
    print(f"  Target (project):  {_conn_label(dest_url)}")
    print(
        "  Window: Fecha de solicitud from first day of prior month through yesterday."
    )
    print()

    try:
        with engine.connect() as conn:
            before = conn.execute(
                text("SELECT COUNT(*) FROM bi_smart_services_report_all")
            ).scalar()
        print(f"Rows in bi_smart_services_report_all before sync: {int(before or 0):,}")

        row_count = run_sync(triggered_by="manual")

        with engine.connect() as conn:
            after = conn.execute(
                text("SELECT COUNT(*) FROM bi_smart_services_report_all")
            ).scalar()
            last_run = conn.execute(
                text(
                    """
                    SELECT started_at, status
                    FROM etl_sync_run
                    WHERE pipeline = 'bi_smart_services_report_all'
                    ORDER BY started_at DESC
                    LIMIT 1
                    """
                )
            ).mappings().first()

        print()
        print(f"Sync OK: {row_count:,} rows loaded.")
        print(f"Rows in bi_smart_services_report_all after sync: {int(after or 0):,}")
        if last_run is not None:
            stamp = last_run["started_at"]
            status = last_run["status"] or "?"
            print(f"etl_sync_run: {stamp} ({status})")
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
