"""Rebuild quickapp_quotes_analytics from all periods in quickapp_quotes."""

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
from services.finance_quickapp_quotes_analytics import refresh_all_quickapp_quotes_analytics
from services.secrets_env import get_database_url


def main() -> int:
    if not get_database_url():
        print("DATABASE_URL is not set.")
        return 1

    try:
        row_count = refresh_all_quickapp_quotes_analytics(eng=engine)
        with engine.connect() as conn:
            periods = conn.execute(
                text(
                    """
                    SELECT year, month, COUNT(*) AS row_count
                    FROM quickapp_quotes_analytics
                    GROUP BY year, month
                    ORDER BY year, month
                    """
                )
            ).mappings().all()
        print(f"Refresh OK: {row_count:,} aggregated row(s).")
        for period in periods:
            print(
                f"  {int(period['year'])}-{int(period['month']):02d}: "
                f"{int(period['row_count']):,} group(s)"
            )
        return 0
    except Exception as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
