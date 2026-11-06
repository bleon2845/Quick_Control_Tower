"""Comprueba la conexión con Microsoft Graph (Outlook). Solo lee; no descarga correos."""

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
    from services.automations.mail import GraphMailClient

    try:
        client = GraphMailClient()
        client.get_access_token()
    except Exception as error:
        print(f"No se obtuvo el token: {error}", file=sys.stderr)
        return 1
    print("1/2 Token de Microsoft obtenido.")

    if not client.mailbox:
        print("2/2 Omitido: completa MS_GRAPH_MAILBOX en .env para probar la lectura.")
        return 0
    try:
        inbox = client.get_inbox_summary()
    except Exception as error:
        print(f"2/2 No se pudo leer el buzón {client.mailbox}: {error}", file=sys.stderr)
        return 1
    print(
        f"2/2 Buzón {client.mailbox}: carpeta '{inbox.get('displayName')}', "
        f"{inbox.get('totalItemCount')} correos ({inbox.get('unreadItemCount')} sin leer)."
    )
    print("Conexión con Outlook correcta.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
