"""Prueba de envío con la API HTTP de Mailgun (sandbox o dominio verificado).

Uso:
  1. En `.env` (o en la shell) defina:
       MAILGUN_API_KEY=key-...
       MAILGUN_DOMAIN=sandbox....mailgun.org
       MAILGUN_FROM=Mailgun Sandbox <postmaster@sandbox....mailgun.org>
  2. python scripts/test_mailgun.py --to brallan.leon@quick.us

Notas:
  - No use la variable API_KEY: en este repo es de Mintsoft.
  - En sandbox, el destinatario debe estar Authorized en Mailgun.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _load_dotenv() -> None:
    env_path = _ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, _, value = raw.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def main() -> int:
    _load_dotenv()

    parser = argparse.ArgumentParser(description="Envía un correo de prueba vía Mailgun API.")
    parser.add_argument(
        "--to",
        required=True,
        help="Correo destino (en sandbox debe estar Authorized Recipients)",
    )
    parser.add_argument(
        "--code",
        default="123456",
        help="Código de verificación de prueba (default: 123456)",
    )
    args = parser.parse_args()

    api_key = (os.getenv("MAILGUN_API_KEY") or "").strip()
    domain = (os.getenv("MAILGUN_DOMAIN") or "").strip()
    from_addr = (
        os.getenv("MAILGUN_FROM")
        or (f"Mailgun Sandbox <postmaster@{domain}>" if domain else "")
    ).strip()

    if not api_key or not domain:
        print(
            "Faltan MAILGUN_API_KEY y/o MAILGUN_DOMAIN en .env o variables de entorno.",
            file=sys.stderr,
        )
        return 1

    try:
        import requests
    except ImportError:
        print("Instale requests: pip install requests", file=sys.stderr)
        return 1

    url = f"https://api.mailgun.net/v3/{domain}/messages"
    payload = {
        "from": from_addr,
        "to": args.to.strip(),
        "subject": "Quick Control Tower — código de verificación (prueba Mailgun)",
        "text": (
            "Quick Control Tower — código de verificación\n\n"
            f"Su código de verificación para iniciar sesión es: {args.code}\n\n"
            "Este es un correo de prueba enviado con Mailgun.\n"
        ),
    }

    print(f"POST {url}")
    print(f"From: {from_addr}")
    print(f"To:   {args.to}")

    response = requests.post(url, auth=("api", api_key), data=payload, timeout=30)

    print(f"Status: {response.status_code}")
    print(f"Body:   {response.text}")

    if response.status_code != 200:
        print(
            "\nSi es sandbox (403/401): agregue el destinatario en "
            "Mailgun → Sending → Domain settings → Authorized Recipients.",
            file=sys.stderr,
        )
        return 1

    print("Correo aceptado por Mailgun.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
