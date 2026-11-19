"""PostgreSQL-backed application users, lockout, and one-time auth codes."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

logger = logging.getLogger(__name__)

UserType = Literal["company", "client"]
AuthCodePurpose = Literal["login_2fa", "password_reset", "invite"]

MAX_PASSWORD_ATTEMPTS = 3
LOCKOUT_MINUTES = 15
LOGIN_CODE_TTL_MINUTES = 10
RESET_CODE_TTL_MINUTES = 15
INVITE_CODE_TTL_MINUTES = 24 * 60
MAX_CODE_ATTEMPTS = 5

__all__ = [
    "AppUser",
    "AuthCodePurpose",
    "INVITE_CODE_TTL_MINUTES",
    "LOCKOUT_MINUTES",
    "LOGIN_CODE_TTL_MINUTES",
    "MAX_CODE_ATTEMPTS",
    "MAX_PASSWORD_ATTEMPTS",
    "RESET_CODE_TTL_MINUTES",
    "UserType",
    "ensure_app_auth_schema",
    "find_user_by_email",
    "find_user_by_id",
    "hash_password",
    "issue_auth_code",
    "is_account_locked",
    "record_failed_password_attempt",
    "record_successful_login",
    "reset_failed_login_attempts",
    "ttl_minutes_for_purpose",
    "update_password",
    "verify_auth_code",
    "verify_password",
]


@dataclass(frozen=True)
class AppUser:
    id: int
    email: str
    user_type: UserType
    client_shortname: str | None
    is_active: bool
    failed_login_count: int
    locked_until: datetime | None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(
        plain_password.encode("utf-8"),
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _generate_numeric_code(length: int = 6) -> str:
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def ensure_app_auth_schema(eng: Engine | None = None) -> None:
    from pathlib import Path

    from services.etl.schema_bootstrap import _sql_statements

    db = eng or engine
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    for script_name in (
        "042_app_auth.sql",
        "043_app_auth_login_log.sql",
        "044_app_profiles_dashboards.sql",
        "054_app_users_names.sql",
        "066_app_auth_invite.sql",
        "070_app_profiles_phase_a.sql",
        "071_app_user_features.sql",
        "072_backfill_company_analyst_features.sql",
    ):
        body = (scripts_dir / script_name).read_text(encoding="utf-8")
        try:
            with db.begin() as conn:
                for stmt in _sql_statements(body):
                    conn.execute(text(stmt))
        except Exception:
            # 066 contains DO $$ blocks that the simple splitter mishandles;
            # later idempotent scripts (070/071) must still apply.
            logger.exception("ensure_app_auth_schema: skipped %s", script_name)


def _row_to_user(row) -> AppUser:
    return AppUser(
        id=int(row.id),
        email=str(row.email),
        user_type=str(row.user_type),  # type: ignore[arg-type]
        client_shortname=str(row.client_shortname).strip()
        if row.client_shortname
        else None,
        is_active=bool(row.is_active),
        failed_login_count=int(row.failed_login_count or 0),
        locked_until=row.locked_until,
    )


def find_user_by_id(user_id: int, *, eng: Engine | None = None) -> AppUser | None:
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, email, user_type, client_shortname, is_active,
                       failed_login_count, locked_until
                FROM app_users
                WHERE id = :id
                LIMIT 1
                """
            ),
            {"id": user_id},
        ).first()
    if row is None:
        return None
    return _row_to_user(row)


def find_user_by_email(email: str, *, eng: Engine | None = None) -> AppUser | None:
    db = eng or engine
    normalized = _normalize_email(email)
    with db.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, email, user_type, client_shortname, is_active,
                       failed_login_count, locked_until
                FROM app_users
                WHERE lower(email) = :email
                LIMIT 1
                """
            ),
            {"email": normalized},
        ).first()
    if row is None:
        return None
    return _row_to_user(row)


def _fetch_password_hash(user_id: int, *, eng: Engine | None = None) -> str | None:
    db = eng or engine
    with db.connect() as conn:
        row = conn.execute(
            text("SELECT password_hash FROM app_users WHERE id = :id"),
            {"id": user_id},
        ).first()
    if row is None:
        return None
    return str(row.password_hash)


def is_account_locked(user: AppUser) -> bool:
    if user.locked_until is None:
        return False
    locked_until = user.locked_until
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    return locked_until > _utcnow()


def record_failed_password_attempt(user_id: int, *, eng: Engine | None = None) -> None:
    db = eng or engine
    with db.begin() as conn:
        row = conn.execute(
            text(
                """
                UPDATE app_users
                SET failed_login_count = failed_login_count + 1,
                    updated_at = now(),
                    locked_until = CASE
                        WHEN failed_login_count + 1 >= :max_attempts
                        THEN now() + (:lockout_minutes || ' minutes')::interval
                        ELSE locked_until
                    END
                WHERE id = :id
                RETURNING failed_login_count, locked_until
                """
            ),
            {
                "id": user_id,
                "max_attempts": MAX_PASSWORD_ATTEMPTS,
                "lockout_minutes": LOCKOUT_MINUTES,
            },
        ).first()
    if row is not None:
        logger.info(
            "Failed login for user_id=%s count=%s locked_until=%s",
            user_id,
            row.failed_login_count,
            row.locked_until,
        )


def reset_failed_login_attempts(user_id: int, *, eng: Engine | None = None) -> None:
    db = eng or engine
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE app_users
                SET failed_login_count = 0,
                    locked_until = NULL,
                    updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": user_id},
        )


def record_successful_login(user_id: int, *, eng: Engine | None = None) -> None:
    db = eng or engine
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE app_users
                SET failed_login_count = 0,
                    locked_until = NULL,
                    last_login_at = now(),
                    updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": user_id},
        )


def update_password(
    user_id: int,
    plain_password: str,
    *,
    eng: Engine | None = None,
) -> None:
    db = eng or engine
    password_hash = hash_password(plain_password)
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE app_users
                SET password_hash = :password_hash,
                    failed_login_count = 0,
                    locked_until = NULL,
                    updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": user_id, "password_hash": password_hash},
        )


def ttl_minutes_for_purpose(purpose: AuthCodePurpose) -> int:
    if purpose == "login_2fa":
        return LOGIN_CODE_TTL_MINUTES
    if purpose == "invite":
        return INVITE_CODE_TTL_MINUTES
    return RESET_CODE_TTL_MINUTES


def issue_auth_code(
    user_id: int,
    *,
    purpose: AuthCodePurpose,
    eng: Engine | None = None,
) -> str:
    db = eng or engine
    ttl_minutes = ttl_minutes_for_purpose(purpose)
    code = _generate_numeric_code()
    code_hash = _hash_code(code)
    expires_at = _utcnow() + timedelta(minutes=ttl_minutes)
    with db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE app_auth_codes
                SET used_at = now()
                WHERE user_id = :user_id
                  AND purpose = :purpose
                  AND used_at IS NULL
                """
            ),
            {"user_id": user_id, "purpose": purpose},
        )
        conn.execute(
            text(
                """
                INSERT INTO app_auth_codes (
                    user_id, code_hash, purpose, expires_at
                ) VALUES (
                    :user_id, :code_hash, :purpose, :expires_at
                )
                """
            ),
            {
                "user_id": user_id,
                "code_hash": code_hash,
                "purpose": purpose,
                "expires_at": expires_at,
            },
        )
    return code


def verify_auth_code(
    user_id: int,
    code: str,
    *,
    purpose: AuthCodePurpose,
    eng: Engine | None = None,
) -> tuple[bool, str | None]:
    db = eng or engine
    submitted_hash = _hash_code(code.strip())
    with db.begin() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, code_hash, expires_at, used_at, attempt_count
                FROM app_auth_codes
                WHERE user_id = :user_id
                  AND purpose = :purpose
                  AND used_at IS NULL
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"user_id": user_id, "purpose": purpose},
        ).first()
        if row is None:
            return False, "No active verification code. Request a new one."

        expires_at = row.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= _utcnow():
            conn.execute(
                text("UPDATE app_auth_codes SET used_at = now() WHERE id = :id"),
                {"id": row.id},
            )
            return False, "The verification code has expired. Request a new one."

        if int(row.attempt_count or 0) >= MAX_CODE_ATTEMPTS:
            conn.execute(
                text("UPDATE app_auth_codes SET used_at = now() WHERE id = :id"),
                {"id": row.id},
            )
            return False, "Too many incorrect code attempts. Request a new code."

        # Constant-time compare (QCT-2026-16); hashes are hex digests of equal length.
        stored_hash = str(row.code_hash)
        try:
            code_ok = hmac.compare_digest(submitted_hash, stored_hash)
        except (TypeError, ValueError):
            code_ok = False
        if not code_ok:
            conn.execute(
                text(
                    """
                    UPDATE app_auth_codes
                    SET attempt_count = attempt_count + 1
                    WHERE id = :id
                    """
                ),
                {"id": row.id},
            )
            remaining = MAX_CODE_ATTEMPTS - int(row.attempt_count or 0) - 1
            if remaining <= 0:
                conn.execute(
                    text("UPDATE app_auth_codes SET used_at = now() WHERE id = :id"),
                    {"id": row.id},
                )
                return False, "Too many incorrect code attempts. Request a new code."
            return False, f"Incorrect verification code. {remaining} attempt(s) left."

        conn.execute(
            text("UPDATE app_auth_codes SET used_at = now() WHERE id = :id"),
            {"id": row.id},
        )
    return True, None


def authenticate_password(
    email: str,
    plain_password: str,
    *,
    eng: Engine | None = None,
) -> tuple[AppUser | None, str | None]:
    user = find_user_by_email(email, eng=eng)
    if user is None:
        return None, "Invalid email or password."
    if not user.is_active:
        return None, "This account is inactive. Contact your administrator."
    if is_account_locked(user):
        locked_until = user.locked_until
        if locked_until and locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        until_label = locked_until.strftime("%Y-%m-%d %H:%M UTC") if locked_until else ""
        return None, f"Account locked after {MAX_PASSWORD_ATTEMPTS} failed attempts. Try again after {until_label}."

    password_hash = _fetch_password_hash(user.id, eng=eng)
    if not password_hash or not verify_password(plain_password, password_hash):
        record_failed_password_attempt(user.id, eng=eng)
        refreshed = find_user_by_email(email, eng=eng)
        if refreshed and is_account_locked(refreshed):
            return None, (
                f"Invalid email or password. Account locked for {LOCKOUT_MINUTES} minutes "
                f"after {MAX_PASSWORD_ATTEMPTS} failed attempts."
            )
        remaining = MAX_PASSWORD_ATTEMPTS - int((refreshed or user).failed_login_count)
        if remaining > 0:
            return None, f"Invalid email or password. {remaining} attempt(s) remaining."
        return None, "Invalid email or password."

    return user, None
