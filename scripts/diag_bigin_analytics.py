"""Diagnóstico rápido de bigin_deal_analytics (bloqueos, filas aprox., lectura mínima)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import create_engine, text

from services.commercial_kpi_matrix import load_analytics_minimal_sql
from services.secrets_env import get_database_url


def main() -> int:
    url = get_database_url()
    if not url:
        print("DATABASE_URL no definida.")
        return 1
    eng = create_engine(url, connect_args={"connect_timeout": 15})
    with eng.connect() as conn:
        db = conn.execute(text("SELECT current_database()")).scalar()
        print(f"Base: {db!r}")

        locks = conn.execute(
            text(
                """
                SELECT l.mode, l.granted, l.pid, a.state, left(a.query, 80) AS query
                FROM pg_locks l
                JOIN pg_class c ON c.oid = l.relation
                LEFT JOIN pg_stat_activity a ON a.pid = l.pid
                WHERE c.relname = 'bigin_deal_analytics'
                """
            )
        ).fetchall()
        print("Bloqueos en bigin_deal_analytics:", locks or "(ninguno)")

        approx = conn.execute(
            text(
                """
                SELECT reltuples::bigint
                FROM pg_class
                WHERE relname = 'bigin_deal_analytics'
                """
            )
        ).scalar()
        print(f"Filas aprox. (pg_class): {approx}")

    with eng.connect() as conn:
        conn.execute(text("SET statement_timeout = '15s'"))
        try:
            one = conn.execute(
                text("SELECT zoho_id FROM bigin_deal_analytics LIMIT 1")
            ).fetchone()
            print("LIMIT 1:", "OK" if one else "tabla vacía")
            conn.commit()
        except Exception as exc:
            conn.rollback()
            print("LIMIT 1 falló (¿ALTER/sync bloqueando?):", exc)

    with eng.connect() as conn:
        try:
            import pandas as pd

            conn.execute(text("SET statement_timeout = '90s'"))
            df = pd.read_sql(text(load_analytics_minimal_sql(include_optional=True)), conn)
            conn.commit()
            print(f"SELECT UI (sin JSON): {len(df)} filas, columnas={list(df.columns)}")
        except Exception as exc:
            conn.rollback()
            print("SELECT UI falló:", exc)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
