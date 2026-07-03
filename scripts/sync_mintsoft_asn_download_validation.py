"""CLI: descarga Mintsoft ASN a tabla plana de validación con api_client_seq."""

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
from services.etl.sync_mintsoft_asn_download_validation import run_sync
from services.secrets_env import get_database_url


def main() -> int:
    if not get_database_url():
        print("DATABASE_URL is not set.")
        return 1

    try:
        row_count = run_sync(triggered_by="manual")
        with engine.connect() as conn:
            by_seq = conn.execute(
                text(
                    """
                    SELECT api_client_seq, COUNT(*) AS row_count
                    FROM mintsoft_asn_download_validation
                    GROUP BY api_client_seq
                    ORDER BY api_client_seq
                    """
                )
            ).mappings().all()
            run_id = conn.execute(
                text(
                    """
                    SELECT validation_run_id::text
                    FROM mintsoft_asn_download_validation
                    LIMIT 1
                    """
                )
            ).scalar()

        print(f"\nSaved {row_count:,} row(s). validation_run_id={run_id or '?'}")
        for row in by_seq:
            print(f"  api_client_seq {int(row['api_client_seq'])}: {int(row['row_count']):,}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
