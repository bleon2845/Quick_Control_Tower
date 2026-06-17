#!/usr/bin/env python3
"""Genera hash bcrypt e imprime SQL para insertar usuarios en ``app_users``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.app_auth_store import hash_password  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create SQL to register a Quick Control Tower application user.",
    )
    parser.add_argument("--email", required=True, help="Login email (unique)")
    parser.add_argument("--password", required=True, help="Initial plaintext password")
    parser.add_argument(
        "--user-type",
        required=True,
        choices=("company", "client"),
        help="company = full app access; client = KPI portals only",
    )
    parser.add_argument(
        "--client-shortname",
        default=None,
        help="Required for client users (e.g. LANDERS). Must match mintsoft analytics client name.",
    )
    args = parser.parse_args()

    email = args.email.strip().lower()
    user_type = args.user_type.strip().lower()
    client_shortname = (args.client_shortname or "").strip().upper() or None

    if user_type == "client" and not client_shortname:
        parser.error("--client-shortname is required when --user-type=client")

    if user_type == "company" and client_shortname:
        parser.error("--client-shortname must be omitted for company users")

    password_hash = hash_password(args.password)
    client_sql = "NULL" if client_shortname is None else f"'{client_shortname}'"

    print(
        f"""
-- Run after scripts/042_app_auth.sql has been applied.
INSERT INTO app_users (email, password_hash, user_type, client_shortname)
VALUES (
    '{email}',
    '{password_hash}',
    '{user_type}',
    {client_sql}
)
ON CONFLICT (email) DO UPDATE
SET password_hash = EXCLUDED.password_hash,
    user_type = EXCLUDED.user_type,
    client_shortname = EXCLUDED.client_shortname,
    is_active = true,
    updated_at = now();
""".strip()
    )


if __name__ == "__main__":
    main()
