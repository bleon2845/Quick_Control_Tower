"""Per-service recipients and message for freight quote notifications."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from sqlalchemy import text

from services.database import engine
from services.public_freight_quotes import (
    SERVICE_TYPES,
    PublicQuoteValidationError,
    ensure_public_freight_quote_schema,
)

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SPLIT_RE = re.compile(r"[\s,;]+")
_MAX_RECIPIENTS = 20
_MAX_MESSAGE = 4000


@dataclass(frozen=True)
class QuoteNoticeSetting:
    message: str | None = None
    recipients: tuple[str, ...] = ()


def parse_notice_recipients(raw: str | list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Accept a comma, semicolon, or newline list and return unique lowercase emails."""
    chunks = [raw] if isinstance(raw, str) else list(raw)
    seen: list[str] = []
    for chunk in chunks:
        for part in _SPLIT_RE.split(chunk or ""):
            email = part.strip().lower()
            if not email:
                continue
            if not _EMAIL_RE.fullmatch(email) or len(email) > 254:
                raise PublicQuoteValidationError(f"{email} is not a valid notification email.")
            if email not in seen:
                seen.append(email)
    if len(seen) > _MAX_RECIPIENTS:
        raise PublicQuoteValidationError(f"Add at most {_MAX_RECIPIENTS} notification emails.")
    return tuple(seen)


def normalize_notice_message(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if len(cleaned) > _MAX_MESSAGE:
        raise PublicQuoteValidationError("The notification message is too long.")
    return cleaned


def list_quote_notifications() -> list[dict[str, object]]:
    """One row per service, even when that service has never been saved."""
    ensure_public_freight_quote_schema()
    sql = text(
        """
        SELECT service_type, message, recipients, updated_at, updated_by
        FROM freight_quote_notification_settings
        """
    )
    with engine.connect() as conn:
        rows = {str(row["service_type"]): row for row in conn.execute(sql).mappings().all()}
    result: list[dict[str, object]] = []
    for service in SERVICE_TYPES:
        row = rows.get(service)
        recipients = parse_notice_recipients(str(row["recipients"])) if row else ()
        result.append(
            {
                "service_type": service,
                "message": (str(row["message"]).strip() if row and row["message"] else ""),
                "recipients": list(recipients),
                "updated_at": row["updated_at"] if row else None,
                "updated_by": row["updated_by"] if row else None,
            }
        )
    return result


def save_quote_notification(
    service_type: str,
    *,
    recipients: str | list[str] | tuple[str, ...],
    updated_by: str,
) -> dict[str, object]:
    if service_type not in SERVICE_TYPES:
        raise PublicQuoteValidationError("Business line is not a supported service.")
    cleaned_recipients = parse_notice_recipients(recipients)
    ensure_public_freight_quote_schema()
    sql = text(
        """
        INSERT INTO freight_quote_notification_settings (
            service_type, recipients, updated_at, updated_by
        ) VALUES (
            :service_type, :recipients, NOW(), :updated_by
        )
        ON CONFLICT (service_type) DO UPDATE SET
            recipients = EXCLUDED.recipients,
            updated_at = NOW(),
            updated_by = EXCLUDED.updated_by
        RETURNING service_type, message, recipients, updated_at, updated_by
        """
    )
    with engine.begin() as conn:
        row = conn.execute(
            sql,
            {
                "service_type": service_type,
                "recipients": ", ".join(cleaned_recipients),
                "updated_by": updated_by.strip() or None,
            },
        ).mappings().one()
    return {
        "service_type": row["service_type"],
        "message": row["message"] or "",
        "recipients": list(cleaned_recipients),
        "updated_at": row["updated_at"],
        "updated_by": row["updated_by"],
    }


def load_quote_notification(service_type: str) -> QuoteNoticeSetting:
    """Settings for one service. A lookup failure leaves the default notice in place."""
    try:
        ensure_public_freight_quote_schema()
        sql = text(
            """
            SELECT message, recipients
            FROM freight_quote_notification_settings
            WHERE service_type = :service_type
            """
        )
        with engine.connect() as conn:
            row = conn.execute(sql, {"service_type": service_type}).mappings().first()
        if row is None:
            return QuoteNoticeSetting()
        return QuoteNoticeSetting(
            message=normalize_notice_message(row["message"]),
            recipients=parse_notice_recipients(str(row["recipients"] or "")),
        )
    except Exception:
        logger.exception("Quote notification settings for %s could not be read", service_type)
        return QuoteNoticeSetting()
