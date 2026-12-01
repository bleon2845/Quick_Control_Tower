"""Scripts 100 and 116 can run again without changing a client request."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT_100 = _ROOT / "scripts" / "100_public_freight_quotes_drayage_price_pending.sql"
_SCRIPT_116 = _ROOT / "scripts" / "116_public_freight_quotes_client_submission.sql"


def _statements(path: Path) -> list[str]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.strip().startswith("--")]
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def _check_body(statement: str) -> str | None:
    if "public_freight_quotes_price_confirmed_chk" not in statement or "CHECK" not in statement.upper():
        return None
    start = statement.upper().index("CHECK")
    body = statement[start + len("CHECK") :].strip()
    if body.startswith("(") and body.endswith(")"):
        return body[1:-1].strip()
    return body


def _apply(connection: sqlite3.Connection, statements: list[str]) -> str | None:
    check: str | None = None
    for statement in statements:
        leading = statement.lstrip().upper()
        if leading.startswith("COMMENT"):
            continue
        found = _check_body(statement)
        if found:
            check = found
            continue
        if leading.startswith("ALTER") and "ADD COLUMN" not in leading:
            continue
        if "ADD COLUMN" in leading:
            _add_column(connection, statement)
            continue
        connection.execute(statement)
    return check


def _add_column(connection: sqlite3.Connection, statement: str) -> None:
    match = re.search(r"ADD COLUMN(?:\s+IF\s+NOT\s+EXISTS)?\s+(\w+)", statement, re.IGNORECASE)
    assert match is not None
    name = match.group(1)
    present = {row[1] for row in connection.execute("PRAGMA table_info(public_freight_quotes)")}
    if name in present:
        return
    connection.execute(re.sub(r"\s+IF\s+NOT\s+EXISTS", "", statement, count=1, flags=re.IGNORECASE))


def _rows(connection: sqlite3.Connection) -> list[tuple[object, ...]]:
    return connection.execute(
        """
        SELECT label, service_type, quote_status, sale_amount, cost_amount, price_confirmed, client_submitted
        FROM public_freight_quotes
        ORDER BY label
        """
    ).fetchall()


def _satisfies(connection: sqlite3.Connection, check: str) -> None:
    broken = connection.execute(
        f"SELECT label FROM public_freight_quotes WHERE NOT ({check})"
    ).fetchall()
    assert broken == []


def test_three_restarts_keep_client_requests_and_repair_old_internal_drayage() -> None:
    script_100 = _statements(_SCRIPT_100)
    script_116 = _statements(_SCRIPT_116)
    assert any("client_submitted IS NOT TRUE" in statement for statement in script_100)
    updates = [statement for statement in script_100 if statement.lstrip().upper().startswith("UPDATE")]
    assert len(updates) == 2
    assert all("client_submitted IS NOT TRUE" in statement for statement in updates)

    connection = sqlite3.connect(":memory:")
    connection.execute(
        """
        CREATE TABLE public_freight_quotes (
            label TEXT PRIMARY KEY,
            service_type TEXT,
            quote_status TEXT,
            sale_amount NUMERIC,
            cost_amount NUMERIC
        )
        """
    )
    check_100 = _apply(connection, script_100)
    check_116 = _apply(connection, script_116)
    assert check_100 is not None and check_116 is not None
    assert " ".join(check_100.split()) == " ".join(check_116.split())

    connection.executemany(
        """
        INSERT INTO public_freight_quotes
            (label, service_type, quote_status, sale_amount, cost_amount, price_confirmed, client_submitted)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("client-local", "Local", "Quoted", None, None, None, 1),
            ("client-drayage", "Drayage", "Quoted", None, None, None, 1),
            ("internal-priced", "Drayage", "Quoted", 500, 400, 1, 0),
            ("internal-pending", "Drayage", "Working On The Price", None, None, 0, 0),
            ("legacy-priced", "Drayage", "Quoted", 250, 200, None, 0),
            ("legacy-open", "Drayage", "Quoted", None, None, None, 0),
        ],
    )
    stable = [row for row in _rows(connection) if not str(row[0]).startswith("legacy-")]

    for _ in range(3):
        _apply(connection, script_100)
        _apply(connection, script_116)

    current = _rows(connection)
    assert [row for row in current if not str(row[0]).startswith("legacy-")] == stable
    by_label = {row[0]: row for row in current}
    assert by_label["legacy-priced"][2:] == ("Quoted", 250, 200, 1, 0)
    assert by_label["legacy-open"][2:] == ("Working On The Price", None, None, 0, 0)
    _satisfies(connection, check_100)
    _satisfies(connection, check_116)
