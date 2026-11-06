"""Lee un PDF local y guarda el tamaño del contenedor (20 o 40)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_SAMPLE = _ROOT / "data" / "MAEU275448374_HBL.pdf"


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


def _tables_missing(error: BaseException) -> bool:
    orig = getattr(error, "orig", None)
    if getattr(orig, "pgcode", None) == "42P01":
        return True
    message = str(error).lower()
    return "does not exist" in message or "no existe" in message


def _print_outcome(outcome: object, *, saved: bool) -> None:
    size = getattr(outcome, "container_size", None)
    status = getattr(outcome, "review_status", "")
    duplicate = bool(getattr(outcome, "duplicate", False))
    confidence = getattr(outcome, "confidence", None)
    if size and (status == "accepted" or duplicate):
        note = " (documento ya procesado)" if duplicate else ""
        print(f"Tamaño del contenedor: {size}{note}")
    else:
        print("Tamaño del contenedor: sin confirmar")
        if size:
            print(f"Candidato: {size}")
    details = outcome.details() if hasattr(outcome, "details") else {}
    labels = {
        "origin_port": "Puerto origen",
        "origin_city": "Ciudad origen",
        "origin_country": "País origen",
        "destination_port": "Puerto destino",
        "destination_city": "Ciudad destino",
        "destination_country": "País destino",
        "package_count": "Bultos",
        "package_type": "Tipo de bulto",
    }
    for key, label in labels.items():
        print(f"{label}: {details.get(key) if details.get(key) is not None else '-'}")
    issues = getattr(outcome, "review_issues", ())
    if issues:
        print(f"Revisión: {', '.join(issues)}")
    if confidence is not None:
        print(f"confianza={confidence}")
    print(f"estado={status}")
    print(f"guardado={'si' if saved else 'no'}")
    print(
        "tokens "
        f"entrada={getattr(outcome, 'input_tokens', 0)} "
        f"salida={getattr(outcome, 'output_tokens', 0)}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lee un PDF y obtiene el tamaño del contenedor (20 o 40)."
    )
    parser.add_argument(
        "pdf",
        nargs="?",
        default=str(_SAMPLE),
        help="Ruta del PDF. Por defecto, el ejemplo en data/.",
    )
    args = parser.parse_args()
    _load_env()

    pdf_path = Path(args.pdf)
    if not pdf_path.is_file():
        print(f"No se encontró el PDF: {pdf_path}", file=sys.stderr)
        return 1

    from services.automations.container_size.run import (
        extract_container_size,
        run_container_size,
    )
    from services.automations.container_size.store import PostgresContainerSizeStore
    from services.automations.claude_client import ClaudeClient

    client = ClaudeClient()
    store = PostgresContainerSizeStore()
    try:
        outcome = run_container_size(pdf_path, client=client, store=store)
    except Exception as error:
        if not _tables_missing(error):
            print(f"No se pudo leer el contenedor: {type(error).__name__}", file=sys.stderr)
            return 1
        try:
            outcome = extract_container_size(pdf_path, client=client)
        except Exception as extract_error:
            print(
                f"No se pudo leer el contenedor: {type(extract_error).__name__}",
                file=sys.stderr,
            )
            return 1
        _print_outcome(outcome, saved=False)
        print(
            "No se guardó. Aplique scripts/093_automation_container_size.sql y vuelva a ejecutar.",
            file=sys.stderr,
        )
        return 1

    _print_outcome(outcome, saved=True)
    return 0 if outcome.review_status == "accepted" or outcome.duplicate else 2


if __name__ == "__main__":
    raise SystemExit(main())
