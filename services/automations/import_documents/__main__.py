"""Revisa el buzón y procesa los documentos de importación.

Uso (desde la raíz del repositorio):
    python -m services.automations.import_documents            # guarda en la base de datos
    python -m services.automations.import_documents --dry-run  # no escribe en la base de datos
    python -m services.automations.import_documents --days 30

El scheduler lo ejecuta cada 30 minutos si ``QCT_IMPORT_DOCUMENTS_ENABLED=true``.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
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


class _MemoryContainerStore:
    """Almacén de BL en memoria para ``--dry-run``."""

    def __init__(self) -> None:
        self.by_hash: dict = {}

    def find_by_hash(self, source_sha256):
        return self.by_hash.get(source_sha256)

    def insert(self, record, run):
        self.by_hash[record.source_sha256] = record
        return len(self.by_hash)

    def insert_run(self, run):
        return 0


class _LazyClaude:
    """Crea el cliente de Claude solo si algún correo llega al paso de lectura."""

    def __init__(self) -> None:
        self._client = None

    def complete_json(self, **kwargs):
        if self._client is None:
            from services.automations.claude_client import ClaudeClient

            self._client = ClaudeClient()
        return self._client.complete_json(**kwargs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=None, help="Días hacia atrás (14 por defecto)")
    parser.add_argument("--dry-run", action="store_true", help="No escribe en la base de datos")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    _load_env()

    from services.automations.import_documents.mintsoft import PostgresAsnLookup
    from services.automations.import_documents.pipeline import (
        DEFAULT_LOOKBACK_DAYS,
        Dependencies,
        container_size_extractor,
        run_import,
    )
    from services.automations.import_documents.store import (
        MemoryImportStore,
        PostgresImportStore,
    )
    from services.automations.mail import GraphMailClient

    triggered_by = os.environ.get("ETL_TRIGGERED_BY") or "manual"
    days = args.days or int(os.environ.get("QCT_IMPORT_DOCUMENTS_DAYS") or DEFAULT_LOOKBACK_DAYS)
    if args.dry_run:
        store = MemoryImportStore()
        container_store = _MemoryContainerStore()
    else:
        from services.automations.container_size.store import PostgresContainerSizeStore

        store = PostgresImportStore()
        container_store = PostgresContainerSizeStore()

    deps = Dependencies(
        graph=GraphMailClient(),
        lookup=PostgresAsnLookup(),
        extractor=container_size_extractor(
            _LazyClaude(), container_store, triggered_by=triggered_by
        ),
        store=store,
    )
    summary = run_import(deps, days=days, triggered_by=triggered_by)

    mode = " (dry-run: no se guardó nada)" if args.dry_run else ""
    print(
        f"Correos encontrados={summary.found} omitidos={summary.skipped} "
        f"procesados={summary.processed} revisión={summary.needs_review} "
        f"fallidos={summary.failed}{mode}"
    )
    for record in summary.records:
        line = f"- [{record.status}] {record.subject}"
        if record.failed_step:
            line += f"\n    paso={record.failed_step}: {record.error_message}"
        print(line)
        for row in record.asn_rows:
            note = f" ({row.review_reason})" if row.review_reason else ""
            print(
                f"    ASN {row.asn_number} → {row.document_name or '-'} "
                f"[{row.review_status}, {row.match_rule or '-'}]{note}"
            )
            bl = container_store.find_by_hash(row.document_sha256) if args.dry_run else None
            if bl is not None:
                print(
                    f"      {bl.container_size or '-'}' | {bl.origin_port} {bl.origin_country} → "
                    f"{bl.destination_port} {bl.destination_country} | "
                    f"{bl.package_count or '-'} {bl.package_type or ''}"
                )
    print(f"tokens entrada={summary.input_tokens} salida={summary.output_tokens}")
    if summary.error:
        print(f"Error: {summary.error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
