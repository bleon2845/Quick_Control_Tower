"""
Normalización de línea de negocio a partir de `deal_name` (Bigin).

Valores canónicos en MAYÚSCULAS para tablas de analítica y pivotes en dashboards.
"""

from __future__ import annotations

import math
import re
from typing import Final

# Orden de columnas en matrices comerciales (Open/Closed Business Line).
BUSINESS_LINE_COLUMNS: Final[tuple[str, ...]] = (
    "LOCAL",
    "DEDICATED",
    "LTL",
    "FTL",
    "DRAYAGE",
    "WAREHOUSE",
    "MULTILINEA",
    "FULFILLMENT",
)

_OTHER: Final[str] = "OTHER"


def _alnum_lower(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def normalize_business_line_from_deal_name(deal_name: object) -> str:
    """
    Infiere una línea de negocio desde el texto del deal y la devuelve en MAYÚSCULAS.

    Tolera errores comunes (warehose, fulfillmet, etc.). Si no coincide, ``OTHER``.
    """
    if deal_name is None:
        return _OTHER
    if isinstance(deal_name, float) and math.isnan(deal_name):
        return _OTHER
    try:
        import pandas as pd

        if pd.api.types.is_scalar(deal_name) and pd.isna(deal_name):
            return _OTHER
    except Exception:
        pass
    text = str(deal_name).strip()
    if not text:
        return _OTHER

    collapsed = _alnum_lower(text)

    # Subcadenas en `collapsed` (sin espacios/puntuación).
    if "multilinea" in collapsed or "multiline" in collapsed:
        return "MULTILINEA"
    if (
        "fulfillment" in collapsed
        or "fulfilment" in collapsed
        or "fulfillmet" in collapsed
        or "fulfilmet" in collapsed
        or "fullfilment" in collapsed
        or "fulfilmnt" in collapsed
    ):
        return "FULFILLMENT"
    if "dedicated" in collapsed:
        return "DEDICATED"
    if "drayage" in collapsed:
        return "DRAYAGE"
    if "warehouse" in collapsed or "warehose" in collapsed or "warehous" in collapsed:
        return "WAREHOUSE"
    if re.search(r"\bftl\b", text, re.IGNORECASE):
        return "FTL"
    if re.search(r"\bltl\b", text, re.IGNORECASE):
        return "LTL"
    if re.search(r"\blocal\b", text, re.IGNORECASE):
        return "LOCAL"

    return _OTHER
