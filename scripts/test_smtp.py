"""Prueba el envío SMTP configurado para códigos 2FA."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Envía un correo de prueba SMTP.")
    parser.add_argument(
        "--to",
        required=True,
        help="Correo destino para la prueba",
    )
    args = parser.parse_args()

    from services.auth_email import email_configured, send_auth_code_email, smtp_settings_summary

    if not email_configured():
        print(
            "SMTP no configurado. Defina SMTP_HOST, SMTP_PORT y credenciales en "
            ".streamlit/secrets.toml o variables de entorno.",
            file=sys.stderr,
        )
        return 1

    print(f"Usando: {smtp_settings_summary()}")
    send_auth_code_email(to_addr=args.to, code="000000")
    print(f"Correo de prueba enviado a {args.to}")
    settings = smtp_settings_summary() or ""
    if "1025" in settings and "plain" in settings.lower():
        print("Si usa Mailpit, revise la bandeja en http://localhost:8025")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
