"""Lista los correos de importación, sus ASN y el PDF del Bill of Lading. No usa Claude.

El PDF se elige sin IA: primero por el nombre del archivo y, si ninguno coincide, por su texto
(para eso descarga los PDF de ese correo en memoria; no los guarda).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

DEFAULT_SUBJECT = "DOCUMENTOS IMPORTACIÓN"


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=30, help="Días hacia atrás (30 por defecto)")
    parser.add_argument("--subject", default=DEFAULT_SUBJECT, help="Texto del asunto")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    _load_env()
    from services.automations.container_size.document_selection import select_bills_of_lading
    from services.automations.container_size.pdf_reader import read_pdf_text
    from services.automations.mail import GraphMailClient
    from services.automations.mail.asn import extract_asn_numbers
    from services.automations.mail.inbox import find_messages_with_pdf

    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    try:
        client = GraphMailClient()
        messages = find_messages_with_pdf(client, subject_contains=args.subject, since=since)
    except Exception as error:
        print(f"No se pudieron leer los correos: {error}", file=sys.stderr)
        return 1

    print(f"Buzón {client.mailbox} | últimos {args.days} días | asunto contiene '{args.subject}'")
    if not messages:
        print("No se encontraron correos.")
        return 0
    for number, message in enumerate(messages, start=1):
        print(f"\n{number}. {message.received_at}  {message.sender}")
        print(f"   Asunto: {message.subject}")
        print(f"   ASN: {', '.join(message.asn_numbers) or 'no encontrados'}")
        print(f"   PDF adjuntos: {', '.join(a.name for a in message.pdf_attachments)}")
        try:
            chosen = select_bills_of_lading(
                message.pdf_attachments,
                name_of=lambda a: a.name,
                text_of=lambda a, m=message: read_pdf_text(
                    client.download_attachment(m.id, a.id)
                ),
            )
        except Exception as error:
            print(f"   BL: error al revisar los PDF ({error})")
            continue
        if chosen is None:
            print("   BL: ninguno (ni el nombre ni el texto lo identifican)")
            continue
        for attachment in chosen.attachments:
            asn = ", ".join(extract_asn_numbers(attachment.name))
            asn_note = f" → ASN {asn}" if asn else ""
            print(f"   BL: {attachment.name} (regla: {chosen.rule}){asn_note}")
    print(f"\nTotal: {len(messages)} correo(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
