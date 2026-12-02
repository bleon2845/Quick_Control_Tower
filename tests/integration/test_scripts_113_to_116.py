"""Scripts 113–116 aplicados dos veces sobre la base de prueba."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.integration.db import ensure_minimal_public_freight_quotes, execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = (
    _ROOT / "scripts" / "113_warehouse_asn_open.sql",
    _ROOT / "scripts" / "114_warehouse_asn_open_detail.sql",
    _ROOT / "scripts" / "115_warehouse_asn_open_receiving.sql",
    _ROOT / "scripts" / "116_public_freight_quotes_client_submission.sql",
)

pytestmark = pytest.mark.integration


def test_scripts_113_to_116_are_idempotent(fresh_db: Engine) -> None:
    # 116 ALTER TABLE public_freight_quotes … — la tabla no la crea ningún
    # script 112+ del repo; stub mínimo documentado en ensure_minimal_public_freight_quotes.
    ensure_minimal_public_freight_quotes(fresh_db)

    for path in _SCRIPTS:
        execute_sql_file(fresh_db, path)
        execute_sql_file(fresh_db, path)

    with fresh_db.connect() as connection:
        assert connection.execute(
            text("SELECT to_regclass('warehouse.asn_open')")
        ).scalar_one()
        assert connection.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'public_freight_quotes'
                  AND column_name = 'client_submitted'
                """
            )
        ).scalar_one()
