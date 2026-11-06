"""Asocia cada ASN del asunto con su Bill of Lading. Sin IA.

Reglas, en orden:
1. Un solo BL en el correo → aplica a todos los ASN (ej. un HBL para OI 26000038-26000041).
2. El número OI está en el nombre del archivo (``BL LANDERS - OI 26000059.PDF``).
3. El número OI está en el texto del PDF (``OI-26000041/38``).
4. El cliente escrito junto al ASN en el asunto está en el nombre del archivo
   (``OI 26000049 LANDERS - OI 26000050 INCAMETAL`` + ``MULTBL INCAMETAL.PDF``).
Un ASN sin BL, o con más de un BL posible, queda en revisión.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from services.automations.mail.asn import extract_asn_numbers
from services.automations.mail.inbox import normalize_text

RULE_SINGLE = "unico_bl"
RULE_NAME = "numero_en_nombre"
RULE_TEXT = "numero_en_pdf"
RULE_CLIENT = "cliente_en_nombre"

# "OI 26000049 LANDERS - OI ..." → la etiqueta es lo que sigue al número hasta " - ", "//" u otro OI.
_LABEL_PATTERN = re.compile(
    r"(?<![A-Z0-9])OI[\s#:.\-]*(\d{6,})(?:\s*[-/]\s*\d{2,}(?![\dA-Z]))*\s+([A-Z][A-Z0-9 &.]*?)\s*(?=$|//|\s-\s|\sOI\b)"
)
_IGNORED_LABEL_WORDS = frozenset({"OI", "USA", "INC", "SAS", "LTD"})


@dataclass(frozen=True)
class DocumentRef:
    key: str  # identificador del BL (por ejemplo, el SHA-256)
    name: str
    text: str


@dataclass(frozen=True)
class Assignment:
    asn_number: str
    document: DocumentRef | None
    rule: str | None
    reason: str | None = None


def subject_labels(subject: str) -> dict[str, str]:
    """Cliente escrito después de cada ASN en el asunto (si existe)."""
    upper = " ".join((subject or "").upper().split())
    labels: dict[str, str] = {}
    for match in _LABEL_PATTERN.finditer(upper):
        label = match.group(2).strip()
        if label and label not in _IGNORED_LABEL_WORDS:
            labels.setdefault(match.group(1), label)
    return labels


def assign_documents(
    asn_numbers: Sequence[str],
    documents: Sequence[DocumentRef],
    *,
    subject: str,
) -> list[Assignment]:
    if not documents:
        return [Assignment(n, None, None, "sin BL") for n in asn_numbers]
    if len(documents) == 1:
        return [Assignment(n, documents[0], RULE_SINGLE) for n in asn_numbers]

    labels = subject_labels(subject)
    by_name = {doc.key: set(extract_asn_numbers(doc.name)) for doc in documents}
    by_text = {doc.key: set(extract_asn_numbers(doc.text)) for doc in documents}
    results: list[Assignment] = []
    for number in asn_numbers:
        result = (
            _unique(number, documents, lambda d: number in by_name[d.key], RULE_NAME)
            or _unique(number, documents, lambda d: number in by_text[d.key], RULE_TEXT)
            or _by_label(number, documents, labels.get(number))
        )
        results.append(result or Assignment(number, None, None, "no se pudo asociar a un BL"))
    return results


def _unique(number, documents, predicate, rule) -> Assignment | None:
    matches = [doc for doc in documents if predicate(doc)]
    if len(matches) == 1:
        return Assignment(number, matches[0], rule)
    if len(matches) > 1:
        return Assignment(number, None, None, "más de un BL posible")
    return None


def _by_label(number, documents, label) -> Assignment | None:
    if not label:
        return None
    needle = normalize_text(label)
    return _unique(
        number,
        documents,
        lambda d: re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", normalize_text(d.name))
        is not None,
        RULE_CLIENT,
    )
