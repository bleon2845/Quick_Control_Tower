"""Aplicar scripts/112 dos veces sobre PostgreSQL local."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_112 = _ROOT / "scripts" / "112_ops_schema_migration.sql"

pytestmark = pytest.mark.integration


def test_script_112_is_idempotent_and_creates_registry(fresh_db: Engine) -> None:
    execute_sql_file(fresh_db, _SCRIPT_112)
    execute_sql_file(fresh_db, _SCRIPT_112)

    with fresh_db.connect() as connection:
        columns = {
            row[0]: row[1]
            for row in connection.execute(
                text(
                    """
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'ops'
                      AND table_name = 'schema_migration'
                    """
                )
            )
        }

    assert columns["number"] == "integer"
    assert columns["filename"] == "text"
    assert columns["checksum"] == "text"
    assert columns["applied_at"].startswith("timestamp")
    assert columns["applied_by"] == "text"
