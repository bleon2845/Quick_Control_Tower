"""Aplana reportes JSON de QuickBooks Online a filas tabulares."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from services.quickbooks_config import REPORT_PROFIT_AND_LOSS, REPORT_PROFIT_AND_LOSS_DETAIL

_DETAIL_COLUMN_ALIASES: dict[str, str] = {
    "date": "txn_date",
    "transaction date": "txn_date",
    "transaction type": "transaction_type",
    "num": "num",
    "name": "name",
    "memo/description": "memo_description",
    "memo": "memo_description",
    "description": "memo_description",
    "split": "split",
    "account": "account",
    "account name": "account",
    "amount": "amount",
    "balance": "balance",
}


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _normalize_label(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().lower().split())


def _col_entry(col_data: list[Any], index: int) -> dict[str, Any]:
    if index < 0 or index >= len(col_data):
        return {}
    cell = col_data[index]
    return cell if isinstance(cell, dict) else {"value": cell}


def _col_value(col_data: list[Any], index: int) -> str:
    raw = _col_entry(col_data, index).get("value")
    if raw is None:
        return ""
    return str(raw).strip()


def _parse_amount(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text or text in {"-", "—"}:
        return None
    if text.startswith("(") and text.endswith(")"):
        text = f"-{text[1:-1]}"
    try:
        return float(text)
    except ValueError:
        return None


def _parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _column_titles(report: dict[str, Any]) -> list[str]:
    columns = _as_list((report.get("Columns") or {}).get("Column"))
    titles: list[str] = []
    for col in columns:
        if not isinstance(col, dict):
            titles.append("")
            continue
        titles.append(str(col.get("ColTitle") or "").strip())
    return titles


def _nested_rows(node: dict[str, Any]) -> list[Any]:
    nested = node.get("Rows")
    if not isinstance(nested, dict):
        return []
    return _as_list(nested.get("Row"))


def flatten_quickbooks_report(
    report: dict[str, Any],
    *,
    entity: str,
    realm_id: str,
    report_name: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    if report_name == REPORT_PROFIT_AND_LOSS_DETAIL:
        return _flatten_profit_and_loss_detail(
            report,
            entity=entity,
            realm_id=realm_id,
            report_name=report_name,
            start_date=start_date,
            end_date=end_date,
        )
    if report_name == REPORT_PROFIT_AND_LOSS:
        return _flatten_profit_and_loss_by_month(
            report,
            entity=entity,
            realm_id=realm_id,
            report_name=report_name,
            start_date=start_date,
            end_date=end_date,
        )
    raise ValueError(f"Reporte QBO no soportado: {report_name}")


def _flatten_profit_and_loss_by_month(
    report: dict[str, Any],
    *,
    entity: str,
    realm_id: str,
    report_name: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    titles = _column_titles(report)
    rows_out: list[dict[str, Any]] = []

    def walk(nodes: list[Any], account_path: str) -> None:
        for node in nodes:
            if not isinstance(node, dict):
                continue
            row_type = str(node.get("type") or node.get("group") or "").strip() or None
            header = node.get("Header") if isinstance(node.get("Header"), dict) else {}
            col_data = _as_list(node.get("ColData") or header.get("ColData"))
            account = _col_value(col_data, 0) or account_path
            nested = _nested_rows(node)
            if nested:
                walk(nested, account)
            if not col_data:
                continue
            if row_type == "Section" and nested:
                continue
            for idx, title in enumerate(titles):
                if idx == 0:
                    continue
                amount = _parse_amount(_col_value(col_data, idx))
                if amount is None:
                    continue
                rows_out.append(
                    _base_row(
                        entity=entity,
                        realm_id=realm_id,
                        report_name=report_name,
                        start_date=start_date,
                        end_date=end_date,
                        row_type=row_type,
                        account=account,
                        period_label=title or None,
                        amount=amount,
                        raw_row=node,
                    )
                )

    root = _as_list((report.get("Rows") or {}).get("Row"))
    walk(root, "")
    return rows_out


def _flatten_profit_and_loss_detail(
    report: dict[str, Any],
    *,
    entity: str,
    realm_id: str,
    report_name: str,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    titles = _column_titles(report)
    field_by_index: dict[int, str] = {}
    for idx, title in enumerate(titles):
        canonical = _DETAIL_COLUMN_ALIASES.get(_normalize_label(title))
        if canonical:
            field_by_index[idx] = canonical

    rows_out: list[dict[str, Any]] = []

    def walk(nodes: list[Any], account_path: str) -> None:
        for node in nodes:
            if not isinstance(node, dict):
                continue
            row_type = str(node.get("type") or node.get("group") or "").strip() or None
            header = node.get("Header") if isinstance(node.get("Header"), dict) else {}
            header_cols = _as_list(header.get("ColData"))
            section_account = _col_value(header_cols, 0) or account_path
            nested = _nested_rows(node)
            if nested:
                walk(nested, section_account)

            col_data = _as_list(node.get("ColData"))
            if row_type != "Data" or not col_data:
                continue

            parsed: dict[str, Any] = {}
            qbo_txn_id: str | None = None
            for idx, field in field_by_index.items():
                entry = _col_entry(col_data, idx)
                value = entry.get("value")
                if field == "txn_date":
                    parsed[field] = _parse_date(value)
                elif field in {"amount", "balance"}:
                    parsed[field] = _parse_amount(value)
                else:
                    text = str(value).strip() if value is not None else ""
                    parsed[field] = text or None
                if field in {"txn_date", "num"} and not qbo_txn_id:
                    ident = entry.get("id")
                    if ident:
                        qbo_txn_id = str(ident)

            account = parsed.get("account") or section_account or None
            rows_out.append(
                _base_row(
                    entity=entity,
                    realm_id=realm_id,
                    report_name=report_name,
                    start_date=start_date,
                    end_date=end_date,
                    row_type=row_type,
                    account=account,
                    txn_date=parsed.get("txn_date"),
                    transaction_type=parsed.get("transaction_type"),
                    num=parsed.get("num"),
                    name=parsed.get("name"),
                    memo_description=parsed.get("memo_description"),
                    split=parsed.get("split"),
                    amount=parsed.get("amount"),
                    balance=parsed.get("balance"),
                    qbo_txn_id=qbo_txn_id,
                    raw_row=node,
                )
            )

    root = _as_list((report.get("Rows") or {}).get("Row"))
    walk(root, "")
    return rows_out


def _base_row(
    *,
    entity: str,
    realm_id: str,
    report_name: str,
    start_date: date,
    end_date: date,
    row_type: str | None = None,
    account: str | None = None,
    txn_date: date | None = None,
    transaction_type: str | None = None,
    num: str | None = None,
    name: str | None = None,
    memo_description: str | None = None,
    split: str | None = None,
    period_label: str | None = None,
    amount: float | None = None,
    balance: float | None = None,
    qbo_txn_id: str | None = None,
    raw_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "entity": entity,
        "realm_id": realm_id,
        "report_name": report_name,
        "start_date": start_date,
        "end_date": end_date,
        "row_type": row_type,
        "account": account or None,
        "txn_date": txn_date,
        "transaction_type": transaction_type,
        "num": num,
        "name": name,
        "memo_description": memo_description,
        "split": split,
        "period_label": period_label,
        "amount": amount,
        "balance": balance,
        "qbo_txn_id": qbo_txn_id,
        "raw_row": raw_row or {},
    }


def qbo_detail_to_register_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convierte filas P&L Detail al mismo shape que el Excel de Analysis."""
    register_rows: list[dict[str, Any]] = []
    for row in rows:
        if str(row.get("row_type") or "").strip() != "Data":
            continue
        txn_date = row.get("txn_date")
        if txn_date is None:
            continue
        num = row.get("num")
        if isinstance(num, str):
            num = num.strip() or None
        register_rows.append(
            {
                "Date": txn_date,
                "Transaction Type": row.get("transaction_type"),
                "Num": num,
                "Name": row.get("name"),
                "Memo/Description": row.get("memo_description"),
                "Account": row.get("account"),
                "Split": row.get("split"),
                "Amount": row.get("amount"),
                "Balance": row.get("balance"),
                "Entity": row.get("entity"),
            }
        )
    return register_rows
