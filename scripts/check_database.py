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
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("OK: conexión a PostgreSQL.")
        return 0
    except Exception as exc:
        print(f"Error de conexión: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())