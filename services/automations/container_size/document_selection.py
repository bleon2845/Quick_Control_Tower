"""Elige los PDF de Bill of Lading entre los adjuntos de un correo. Sin IA.

Un correo puede traer varios BL (por ejemplo uno de LANDERS y otro de INCAMETAL, cada uno con
su ASN), así que se devuelven todos los que cumplen la mejor regla.

Regla 1 (nombre del archivo):
  a) el nombre dice HBL / HOUSE B/L → esos PDF.
  b) si no, el nombre dice BL, B/L, B-L, MBL, MULTBL, BOL o BILL OF LADING.
Regla 2 (texto del PDF), solo si ningún nombre coincide:
  el texto contiene "BILL OF LADING" (o "B/L NO"). Se prefieren los que además dicen HOUSE/HBL.
Si nada coincide, el correo queda sin documento (por ejemplo, si solo trae un booking).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

BY_NAME = "nombre"
BY_TEXT = "texto"

_SEPARATORS = re.compile(r"[_\-.()\[\]]+")
# Las letras alrededor no cuentan: "TABLE" no es "BL". "B L" cubre "B-L" y "B_L".
_HBL_NAME = re.compile(r"(?<![A-Z])(H\s*B\s*/?\s*L|HOUSE\s*B\s*/?\s*L|HOUSE\s+BILL)(?![A-Z])")
_BL_NAME = re.compile(
    r"(?<![A-Z])(MULTI?\s*)?(M?\s*B\s*/?\s*L|BOL|BILL\s+OF\s+LADING)(?![A-Z])"
)
_BL_TEXT = re.compile(r"BILL\s+OF\s+LADING|B\s*/\s*L\s+NO")
_HOUSE_TEXT = re.compile(r"(?<![A-Z])(HOUSE|HBL)(?![A-Z])")

A = TypeVar("A")


@dataclass(frozen=True)
class BillSelection(Generic[A]):
    attachments: list[A]
    rule: str  # BY_NAME o BY_TEXT


def _clean_name(name: str) -> str:
    stem = re.sub(r"\.pdf$", "", (name or "").strip(), flags=re.IGNORECASE)
    return " ".join(_SEPARATORS.sub(" ", stem.upper()).split())


def name_rank(name: str) -> int:
    """2 = nombre de HBL, 1 = nombre de otro BL, 0 = no parece BL."""
    clean = _clean_name(name)
    if _HBL_NAME.search(clean):
        return 2
    if _BL_NAME.search(clean):
        return 1
    return 0


def text_rank(text: str) -> int:
    """2 = texto de HBL, 1 = texto de BL, 0 = no es BL."""
    upper = (text or "").upper()
    if not _BL_TEXT.search(upper):
        return 0
    return 2 if _HOUSE_TEXT.search(upper) else 1


def select_bills_of_lading(
    attachments: Sequence[A],
    *,
    name_of: Callable[[A], str],
    text_of: Callable[[A], str],
) -> BillSelection[A] | None:
    """``text_of`` solo se llama si ningún nombre coincide (descargar cuesta tiempo)."""
    if not attachments:
        return None
    winners = _top(attachments, lambda item: name_rank(name_of(item)))
    if winners:
        return BillSelection(attachments=winners, rule=BY_NAME)
    winners = _top(attachments, lambda item: text_rank(text_of(item)))
    if winners:
        return BillSelection(attachments=winners, rule=BY_TEXT)
    return None


def _top(items: Sequence[A], rank: Callable[[A], int]) -> list[A]:
    scores = [rank(item) for item in items]
    best = max(scores)
    if best == 0:
        return []
    return [item for item, score in zip(items, scores) if score == best]
