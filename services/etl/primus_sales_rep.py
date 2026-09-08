"""Resolve Primus Sales Rep from booking payload (Transport ``user_name`` / Comercial)."""

from __future__ import annotations

import re
from typing import Any

_LOGIN_DOT_RE = re.compile(r"^[a-z0-9]+(?:\.[a-z0-9]+)+$", re.IGNORECASE)
_MULTI_SPACE_RE = re.compile(r"\s+")


def _as_nonempty_text(val: object) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return text or None


def normalize_sales_rep_display_name(val: object) -> str | None:
    """
    Canonical display name for Sales Rep / Comercial.

    - Collapses whitespace (``Santiago  Dossman`` → ``Santiago Dossman``)
    - Converts login-style ``first.last`` / ``a.b.c`` → Title Case words
    """
    text = _as_nonempty_text(val)
    if text is None:
        return None
    if _LOGIN_DOT_RE.fullmatch(text):
        text = text.replace(".", " ")
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    if not text:
        return None
    # Title-case words while preserving intentional all-caps tokens of length <= 3 (e.g. LTL).
    parts: list[str] = []
    for word in text.split(" "):
        if word.isupper() and len(word) <= 3:
            parts.append(word)
        else:
            parts.append(word[:1].upper() + word[1:].lower() if word else word)
    return " ".join(parts)


def sales_rep_name_from_contact(contact: object) -> str | None:
    """``contactInformation.salesRep[0].name`` when present."""
    if not isinstance(contact, dict):
        return None
    sales = contact.get("salesRep")
    if not isinstance(sales, list) or not sales:
        return None
    first = sales[0]
    if not isinstance(first, dict):
        return None
    return normalize_sales_rep_display_name(first.get("name"))


def resolve_sales_rep_name(
    row: dict[str, Any] | None,
    *,
    fallback: object = None,
) -> str | None:
    """
    Prefer ``contactInformation.salesRep[0].name``.

    Fallback order: explicit ``fallback`` → top-level ``userName`` → ``user_name``.
    All values are normalized so login-style names merge with display names.
    """
    if isinstance(row, dict):
        from_contact = sales_rep_name_from_contact(row.get("contactInformation"))
        if from_contact:
            return from_contact
        nested = row.get("payload")
        if isinstance(nested, dict):
            from_payload = sales_rep_name_from_contact(nested.get("contactInformation"))
            if from_payload:
                return from_payload
        for key in ("userName", "user_name"):
            login = normalize_sales_rep_display_name(row.get(key))
            if login:
                return login
    return normalize_sales_rep_display_name(fallback)
