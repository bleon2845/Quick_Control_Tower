"""Remove demo app_users and set passwords for named company accounts.

Does not print secrets. Password comes from QCT_RESET_PASSWORD.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", encoding="latin-1")
except ImportError:
    pass

from sqlalchemy import text

from services.app_auth_store import hash_password
from services.database import engine

DELETE_EMAILS = (
    "admin@quick.com",
    "analyst@quick.com",
)
RESET_EMAILS = (
    "alfonso.cruz@quick.us",
    "yesnery.herrera@quick.us",
)


def main() -> int:
    password = os.environ.get("QCT_RESET_PASSWORD", "").strip()
    if not password:
        print("Set QCT_RESET_PASSWORD before running.", file=sys.stderr)
        return 1

    pw_hash = hash_password(password)

    with engine.begin() as conn:
        deleted = conn.execute(
            text(
                """
                DELETE FROM app_users
                WHERE lower(email) = ANY(:emails)
                RETURNING id, email
                """
            ),
            {"emails": list(DELETE_EMAILS)},
        ).fetchall()

        reset_rows = []
        for email in RESET_EMAILS:
            row = conn.execute(
                text(
                    """
                    UPDATE app_users
                    SET password_hash = :password_hash,
                        is_active = TRUE,
                        failed_login_count = 0,
                        locked_until = NULL,
                        updated_at = now()
                    WHERE lower(email) = :email
                    RETURNING id, email, is_active
                    """
                ),
                {"password_hash": pw_hash, "email": email},
            ).fetchone()
            if row is not None:
                conn.execute(
                    text(
                        """
                        UPDATE app_auth_codes
                        SET used_at = now()
                        WHERE user_id = :user_id
                          AND purpose = 'invite'
                          AND used_at IS NULL
                        """
                    ),
                    {"user_id": row.id},
                )
                reset_rows.append(row)

    print("deleted:")
    for row in deleted:
        print(f"  {row.id} {row.email}")
    if not deleted:
        print("  (none)")

    print("password reset + activated:")
    for row in reset_rows:
        print(f"  {row.id} {row.email}")
    missing = [email for email in RESET_EMAILS if email not in {r.email for r in reset_rows}]
    for email in missing:
        print(f"  missing: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
