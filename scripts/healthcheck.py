"""
Healthcheck para Docker / IT: PostgreSQL + smoke de importación de la app.

Salida: 0 = OK, 1 = fallo crítico, 2 = aviso (BD sin tablas esperadas).
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _smoke_imports() -> None:
    import services.secrets_env  # noqa: F401
    import services.easypost_rates_service  # noqa: F401
    import services.etl.scheduler.scheduler  # noqa: F401


def main() -> int:
    try:
        _smoke_imports()
    except Exception as exc:
        print(f"SMOKE FAIL: no se pudieron importar módulos base: {exc}")
        return 1

    from scripts.check_database import main as check_db

    code = check_db()
    if code == 1:
        print("HEALTHCHECK FAIL: base de datos")
        return 1
    if code == 2:
        print("HEALTHCHECK WARN: BD sin tablas esperadas (ejecutar ETL inicial)")
    else:
        print("HEALTHCHECK OK")
    # Docker marca unhealthy solo con salida != 0; avisos de esquema vacío no detienen el contenedor.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
