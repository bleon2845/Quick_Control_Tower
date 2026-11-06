"""Comprueba la clave y el modelo de Claude. No lee correos ni PDFs."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    env_path = _ROOT / ".env"
    try:
        load_dotenv(env_path)
    except UnicodeDecodeError:
        load_dotenv(env_path, encoding="cp1252")


def main() -> int:
    _load_env()
    from services.automations.connection_check import run_connection_check

    try:
        result = run_connection_check()
    except Exception as error:
        print(f"No se pudo conectar con Claude: {error}", file=sys.stderr)
        return 1

    output = result.output
    print(f"modelo={result.usage.model}")
    print(f"ok={output.ok} echo={output.echo}")
    print(
        "tokens "
        f"entrada={result.usage.input_tokens} "
        f"salida={result.usage.output_tokens}"
    )
    if not output.ok or output.echo != "ready":
        print("La respuesta no confirma la conexión.", file=sys.stderr)
        return 1
    print("Conexión con Claude correcta.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
