"""
Compara ProfitAndLossDetail en ``quickbooks_qbo_extract_test`` vs el registro
cargado en ``quickbooks`` (Blue Jay + Quick Logistics) para un mes.

Escribe:
  - filas en ``quickbooks_qbo_extract_compare``
  - CSV en ``data/qbo-extract-review/``

Ejemplo:
  python scripts/compare_qbo_extract_vs_upload.py --year 2026 --month 9
"""

from __future__ import annotations

import argparse
import csv
import sys
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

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

from sqlalchemy import bindparam, text

from services.database import engine
from services.etl.schema_bootstrap import ensure_quickbooks_qbo_extract_test_schema
from services.finance_analytics_persist import bulk_execute_records
from services.finance_business_line import ENTITY_BLUE_JAY, ENTITY_QUICK_LOGISTICS
from services.quickbooks_config import REPORT_PROFIT_AND_LOSS_DETAIL

_EXPORT_DIR = _ROOT / "data" / "qbo-extract-review"

_DELETE_COMPARE_SQL = text(
    """
    DELETE FROM quickbooks_qbo_extract_compare
    WHERE period_year = :year
      AND period_month = :month
    """
)

_INSERT_COMPARE_SQL = text(
    """
    INSERT INTO quickbooks_qbo_extract_compare (
        period_year, period_month, entity, match_status, txn_date, num, name,
        transaction_type, qbo_account, upload_account, qbo_amount, upload_amount,
        amount_delta, qbo_memo, upload_memo, compared_at
    )
    VALUES (
        :period_year, :period_month, :entity, :match_status, :txn_date, :num, :name,
        :transaction_type, :qbo_account, :upload_account, :qbo_amount, :upload_amount,
        :amount_delta, :qbo_memo, :upload_memo, now()
    )
    """
)

_QBO_SQL = text(
    """
    SELECT
        entity,
        txn_date,
        num,
        name,
        transaction_type,
        account,
        memo_description,
        amount
    FROM quickbooks_qbo_extract_test
    WHERE report_name = :report_name
      AND start_date = :start_date
      AND end_date = :end_date
      AND entity IN :entities
      AND row_type = 'Data'
    """
).bindparams(bindparam("entities", expanding=True))

_UPLOAD_SQL = text(
    """
    SELECT
        entity,
        date AS txn_date,
        num,
        name,
        transaction_type,
        account,
        memo_description,
        amount
    FROM quickbooks
    WHERE date >= :start_date
      AND date <= :end_date
      AND entity IN :entities
    """
).bindparams(bindparam("entities", expanding=True))

_SUMMARY_SQL = text(
    """
    SELECT
        entity,
        match_status,
        COUNT(*) AS rows,
        COALESCE(SUM(qbo_amount), 0) AS qbo_amount,
        COALESCE(SUM(upload_amount), 0) AS upload_amount
    FROM quickbooks_qbo_extract_compare
    WHERE period_year = :year
      AND period_month = :month
    GROUP BY entity, match_status
    ORDER BY entity, match_status
    """
)


def _money(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _norm(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _row_key(row: dict[str, Any]) -> tuple[str, date | None, str, str, Decimal]:
    amount = _money(row.get("amount")) or Decimal("0.00")
    txn_date = row.get("txn_date")
    if hasattr(txn_date, "date") and not isinstance(txn_date, date):
        txn_date = txn_date.date()
    return (
        _norm(row.get("entity")),
        txn_date,
        _norm(row.get("num")),
        _norm(row.get("name")).lower(),
        amount,
    )


def _as_dict(row: Any) -> dict[str, Any]:
    return dict(row)


def _compare_rows(
    qbo_rows: list[dict[str, Any]],
    upload_rows: list[dict[str, Any]],
    *,
    year: int,
    month: int,
) -> list[dict[str, Any]]:
    upload_by_key: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for row in upload_rows:
        upload_by_key[_row_key(row)].append(row)

    used_upload: set[int] = set()
    compared: list[dict[str, Any]] = []

    def payload(
        *,
        status: str,
        entity: str,
        txn_date: Any,
        num: str | None,
        name: str | None,
        transaction_type: str | None,
        qbo: dict[str, Any] | None,
        upload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        qbo_amount = _money((qbo or {}).get("amount"))
        upload_amount = _money((upload or {}).get("amount"))
        delta = None
        if qbo_amount is not None and upload_amount is not None:
            delta = qbo_amount - upload_amount
        return {
            "period_year": year,
            "period_month": month,
            "entity": entity,
            "match_status": status,
            "txn_date": txn_date,
            "num": num,
            "name": name,
            "transaction_type": transaction_type,
            "qbo_account": (qbo or {}).get("account"),
            "upload_account": (upload or {}).get("account"),
            "qbo_amount": qbo_amount,
            "upload_amount": upload_amount,
            "amount_delta": delta,
            "qbo_memo": (qbo or {}).get("memo_description"),
            "upload_memo": (upload or {}).get("memo_description"),
        }

    for qbo in qbo_rows:
        key = _row_key(qbo)
        bucket = upload_by_key.get(key) or []
        match = None
        for candidate in bucket:
            cid = id(candidate)
            if cid in used_upload:
                continue
            used_upload.add(cid)
            match = candidate
            break
        if match is None:
            compared.append(
                payload(
                    status="ONLY_QBO",
                    entity=_norm(qbo.get("entity")),
                    txn_date=qbo.get("txn_date"),
                    num=_norm(qbo.get("num")) or None,
                    name=_norm(qbo.get("name")) or None,
                    transaction_type=_norm(qbo.get("transaction_type")) or None,
                    qbo=qbo,
                    upload=None,
                )
            )
            continue
        compared.append(
            payload(
                status="MATCHED",
                entity=_norm(qbo.get("entity")),
                txn_date=qbo.get("txn_date"),
                num=_norm(qbo.get("num")) or None,
                name=_norm(qbo.get("name")) or None,
                transaction_type=_norm(qbo.get("transaction_type"))
                or _norm(match.get("transaction_type"))
                or None,
                qbo=qbo,
                upload=match,
            )
        )

    for upload in upload_rows:
        if id(upload) in used_upload:
            continue
        compared.append(
            payload(
                status="ONLY_UPLOAD",
                entity=_norm(upload.get("entity")),
                txn_date=upload.get("txn_date"),
                num=_norm(upload.get("num")) or None,
                name=_norm(upload.get("name")) or None,
                transaction_type=_norm(upload.get("transaction_type")) or None,
                qbo=None,
                upload=upload,
            )
        )
    return compared


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            out = {}
            for key in fieldnames:
                value = row.get(key)
                if isinstance(value, Decimal):
                    out[key] = f"{value:.2f}"
                elif isinstance(value, date):
                    out[key] = value.isoformat()
                else:
                    out[key] = value
            writer.writerow(out)


def run_compare(*, year: int, month: int) -> dict[str, Any]:
    start_date = date(year, month, 1)
    end_date = date(year, month, monthrange(year, month)[1])
    entities = [ENTITY_BLUE_JAY, ENTITY_QUICK_LOGISTICS]
    ensure_quickbooks_qbo_extract_test_schema(engine)

    with engine.connect() as conn:
        qbo_rows = [
            _as_dict(r)
            for r in conn.execute(
                _QBO_SQL,
                {
                    "report_name": REPORT_PROFIT_AND_LOSS_DETAIL,
                    "start_date": start_date,
                    "end_date": end_date,
                    "entities": entities,
                },
            )
            .mappings()
            .all()
        ]
        upload_rows = [
            _as_dict(r)
            for r in conn.execute(
                _UPLOAD_SQL,
                {
                    "start_date": start_date,
                    "end_date": end_date,
                    "entities": entities,
                },
            )
            .mappings()
            .all()
        ]

    compared = _compare_rows(qbo_rows, upload_rows, year=year, month=month)
    with engine.begin() as conn:
        conn.execute(_DELETE_COMPARE_SQL, {"year": year, "month": month})
        if compared:
            bulk_execute_records(conn, _INSERT_COMPARE_SQL, compared, batch_size=200)

    stamp = f"{year}-{month:02d}"
    extract_fields = [
        "entity",
        "txn_date",
        "num",
        "name",
        "transaction_type",
        "account",
        "memo_description",
        "amount",
    ]
    compare_fields = [
        "period_year",
        "period_month",
        "entity",
        "match_status",
        "txn_date",
        "num",
        "name",
        "transaction_type",
        "qbo_account",
        "upload_account",
        "qbo_amount",
        "upload_amount",
        "amount_delta",
        "qbo_memo",
        "upload_memo",
    ]
    _write_csv(_EXPORT_DIR / f"qbo-pnl-detail-{stamp}.csv", qbo_rows, extract_fields)
    _write_csv(_EXPORT_DIR / f"upload-quickbooks-{stamp}.csv", upload_rows, extract_fields)
    _write_csv(_EXPORT_DIR / f"compare-qbo-vs-upload-{stamp}.csv", compared, compare_fields)

    with engine.connect() as conn:
        summary = [
            _as_dict(r)
            for r in conn.execute(_SUMMARY_SQL, {"year": year, "month": month}).mappings().all()
        ]
    _write_csv(
        _EXPORT_DIR / f"compare-summary-{stamp}.csv",
        summary,
        ["entity", "match_status", "rows", "qbo_amount", "upload_amount"],
    )
    return {
        "year": year,
        "month": month,
        "qbo_rows": len(qbo_rows),
        "upload_rows": len(upload_rows),
        "compare_rows": len(compared),
        "summary": summary,
        "export_dir": str(_EXPORT_DIR),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compara P&L Detail QBO vs registro cargado en quickbooks."
    )
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--month", type=int, required=True)
    args = parser.parse_args(argv)
    if args.month < 1 or args.month > 12:
        print("month must be 1-12")
        return 1
    result = run_compare(year=args.year, month=args.month)
    print(
        f"Compare {result['year']}-{result['month']:02d}: "
        f"QBO={result['qbo_rows']:,} upload={result['upload_rows']:,} "
        f"compare={result['compare_rows']:,}"
    )
    for row in result["summary"]:
        print(
            f"  {row['entity']} {row['match_status']}: "
            f"rows={int(row['rows']):,} "
            f"qbo={row['qbo_amount']} upload={row['upload_amount']}"
        )
    print(f"CSV: {result['export_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
