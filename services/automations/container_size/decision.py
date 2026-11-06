"""El modelo extrae. Estas reglas deciden si el resultado se acepta."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

ACCEPTED = "accepted"
NEEDS_REVIEW = "needs_review"
MIN_CONFIDENCE = 0.8

ContainerFeet = Literal["20", "40"]

_COUNTRY_CODE = re.compile(r"^[A-Z]{2}$")
_PACKAGE_TOKEN = re.compile(
    r"(?<!\d)(\d{1,7})\s*(CARTONS?|CASES?|PALLETS?|PACKAGES?|BOXES?)\b",
    re.IGNORECASE,
)
_CONTAINER_MARK = re.compile(r"\d+\s*[*xX]\s*\d+|HQ|GP\b", re.IGNORECASE)


class ContainerSizeExtraction(BaseModel):
    container_size: ContainerFeet | None = None
    origin_port: str | None = None
    origin_city: str | None = None
    origin_country: str | None = None
    destination_port: str | None = None
    destination_city: str | None = None
    destination_country: str | None = None
    package_count: int | None = None
    package_type: str | None = None
    confidence: float = Field(ge=0, le=1)


def clean_extraction(extraction: ContainerSizeExtraction) -> ContainerSizeExtraction:
    """Normaliza textos: mayúsculas, sin espacios sobrantes, vacío → None."""
    updates: dict[str, object] = {}
    for name in (
        "origin_port",
        "origin_city",
        "origin_country",
        "destination_port",
        "destination_city",
        "destination_country",
        "package_type",
    ):
        value = getattr(extraction, name)
        cleaned = " ".join(str(value).upper().split()) if value is not None else ""
        updates[name] = cleaned or None
    count = extraction.package_count
    updates["package_count"] = count if count is not None and count > 0 else None
    return extraction.model_copy(update=updates)


def packages_from_text(document_text: str | None) -> tuple[int, str] | None:
    """Cantidad y tipo cuando el PDF los escribe pegados, como 1283CARTONS."""
    if not document_text:
        return None
    matches = list(_PACKAGE_TOKEN.finditer(document_text))
    if not matches:
        return None
    chosen = matches[0]
    for match in matches:
        line_start = document_text.rfind("\n", 0, match.start()) + 1
        line_end = document_text.find("\n", match.end())
        line = document_text[line_start: line_end if line_end != -1 else None]
        if _CONTAINER_MARK.search(line):
            chosen = match
            break
    count = int(chosen.group(1))
    if count <= 0:
        return None
    return count, chosen.group(2).upper()


def fill_missing_packages(
    extraction: ContainerSizeExtraction, document_text: str | None
) -> ContainerSizeExtraction:
    """Completa cajas que el modelo dejó vacías y el texto sí trae."""
    if extraction.package_count is not None:
        return extraction
    found = packages_from_text(document_text)
    if found is None:
        return extraction
    count, kind = found
    return extraction.model_copy(update={"package_count": count, "package_type": kind})


def review_issues(extraction: ContainerSizeExtraction) -> list[str]:
    """Motivos para mandar el caso a revisión. Lista vacía = aceptado.

    La cantidad de cajas es opcional: no todos los documentos la traen.
    """
    issues: list[str] = []
    if extraction.container_size not in ("20", "40"):
        issues.append("sin tamaño de contenedor")
    if extraction.confidence < MIN_CONFIDENCE:
        issues.append("confianza baja")
    if not extraction.origin_port:
        issues.append("sin puerto de origen")
    if not extraction.destination_port:
        issues.append("sin puerto de destino")
    for label, code in (
        ("origen", extraction.origin_country),
        ("destino", extraction.destination_country),
    ):
        if code is not None and not _COUNTRY_CODE.match(code):
            issues.append(f"país de {label} no válido")
    return issues


def review_status(extraction: ContainerSizeExtraction) -> str:
    return NEEDS_REVIEW if review_issues(extraction) else ACCEPTED
