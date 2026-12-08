"""Validación de códigos de motivo contra el catálogo."""

from __future__ import annotations

from qct.modules.yms.application.ports import CatalogReadModel
from qct.modules.yms.domain.errors import ReasonRequired, YmsError


def require_valid_reason(
    catalog: CatalogReadModel,
    *,
    action: str,
    reason_code: str,
    comment: str | None,
) -> str:
    """Exige un código activo; si es ``other``, el comentario es obligatorio."""
    code = (reason_code or "").strip()
    if not code:
        raise ReasonRequired("reason_code is required")
    rows = catalog.reason_codes(action)
    match = next((row for row in rows if row.code == code and row.is_active), None)
    if match is None:
        raise YmsError(f"unknown or inactive reason_code {code!r} for action {action}")
    if code == "other" and not (comment or "").strip():
        raise ReasonRequired("comment is required when reason_code is other")
    return code
