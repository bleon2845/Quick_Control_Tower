"""Apply DDL from scripts/ so sync works on empty RDS databases."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, text


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]

def _sql_statements(sql: str) -> list[str]:
    statements: list[str] = []
    for raw in sql.split(";"):
        lines: list[str] = []
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("--"):
                continue
            lines.append(line)
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    return statements

def ensure_bigin_schema(engine: Engine) -> None:
    """Create bigin_deal and bigin_sync_deals_run if missing (idempotent)."""
    scripts_dir = _project_root() / "scripts"
    for fname in ("001_bigin_deals.sql", "002_bigin_sync_deals_run.sql"):
        path = scripts_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))
