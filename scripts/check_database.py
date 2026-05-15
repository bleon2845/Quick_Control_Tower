from __future__ import annotations

import sys
from pathlib import Path

# Permite importar `services` al ejecutar: python scripts/check_database.py
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import create_engine, text

from services.secrets_env import get_database_url


def main() -> int:
    url = get_database_url()
    if not url:
        print(
            "DATABASE_URL no está definida. "
            "Añádela en .streamlit/secrets.toml o exporta la variable de entorno DATABASE_URL."
        )
        return 1

    try:
        engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 15},
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db = conn.execute(text("SELECT current_database()")).scalar()
            exists = conn.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.tables
                        WHERE table_schema = 'public'
                          AND table_name = 'bigin_deal_analytics'
                    )
                    """
                )
            ).scalar()
            print(f"OK: conexión a PostgreSQL (base={db!r}).")
            if not exists:
                print("AVISO: la tabla public.bigin_deal_analytics no existe. Ejecuta el ETL o scripts/006.")
                return 2
            approx = conn.execute(
                text(
                    "SELECT reltuples::bigint FROM pg_class WHERE relname = 'bigin_deal_analytics'"
                )
            ).scalar()
            print(f"OK: bigin_deal_analytics ~{int(approx or 0)} filas (estimado).")
            locks = conn.execute(
                text(
                    """
                    SELECT l.mode, l.granted, l.pid
                    FROM pg_locks l
                    JOIN pg_class c ON c.oid = l.relation
                    WHERE c.relname = 'bigin_deal_analytics' AND NOT l.granted
                    """
                )
            ).fetchall()
            if locks:
                print(
                    "AVISO: hay bloqueos pendientes en bigin_deal_analytics (¿ALTER o sync?). "
                    "Ejecuta: python scripts/diag_bigin_analytics.py"
                )
                return 2
        return 0
    except Exception as exc:
        print(f"Error de conexión o consulta: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())