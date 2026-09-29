"""Export ProfitAndLoss summary rows from quickbooks_qbo_extract_test to CSV."""

from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    try:
        load_dotenv(_ROOT / ".env")
    except UnicodeDecodeError:
        load_dotenv(_ROOT / ".env", encoding="cp1252")
except ImportError:
    pass

from sqlalchemy import text

from services.database import engine

_OUT = _ROOT / "data" / "qbo-extract-review" / "qbo-pnl-summary-2026-09.csv"


def main() -> int:
    _OUT.parent.mkdir(parents=True, exist_ok=True)
    sql = text(
        """
        SELECT entity, account, period_label, row_type, amount
        FROM quickbooks_qbo_extract_test
        WHERE report_name = 'ProfitAndLoss'
          AND start_date = :start
          AND end_date = :end
          AND COALESCE(period_label, '') <> 'Total'
        ORDER BY entity, account, period_label
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(
            sql, {"start": date(2026, 9, 1), "end": date(2026, 9, 30)}
        ).mappings().all()
    with _OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["entity", "account", "period_label", "row_type", "amount"],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "entity": row["entity"],
                    "account": row["account"],
                    "period_label": row["period_label"],
                    "row_type": row["row_type"],
                    "amount": f"{row['amount']:.2f}" if row["amount"] is not None else "",
                }
            )
    print(f"{_OUT} rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
