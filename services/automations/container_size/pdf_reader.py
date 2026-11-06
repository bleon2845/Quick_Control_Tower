"""Texto e imagen del PDF para que el modelo lo lea.

- El texto conserva la posición de las columnas (``layout=True``), así los valores quedan
  debajo de su encabezado aunque cada documento tenga otro formato.
- Siempre va la imagen de la primera página: los BL son tablas y la imagen muestra qué
  valor pertenece a cada casilla. Si casi no hay texto (escaneado), van hasta 3 páginas.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MIN_TEXT_CHARS = 40
MAX_IMAGE_PAGES = 3
IMAGE_RESOLUTION = 120


@dataclass(frozen=True)
class PdfContent:
    text: str
    images: tuple[bytes, ...]


def read_pdf_content(source: Path | bytes) -> PdfContent:
    import pdfplumber

    with pdfplumber.open(_as_file(source)) as pdf:
        text = _layout_text(pdf.pages)
        if len(text) >= MIN_TEXT_CHARS:
            images = tuple(_page_png(page) for page in pdf.pages[:1])
            return PdfContent(text=text, images=images)
        images = tuple(_page_png(page) for page in pdf.pages[:MAX_IMAGE_PAGES])
    return PdfContent(text="", images=images)


def read_pdf_text(source: Path | bytes) -> str:
    """Solo el texto (sin imágenes). Sirve para elegir el documento sin IA."""
    import pdfplumber

    try:
        with pdfplumber.open(_as_file(source)) as pdf:
            return "\n".join((page.extract_text() or "") for page in pdf.pages)
    except Exception:
        # Un adjunto dañado o protegido no debe detener la revisión de los demás.
        return ""


def _as_file(source: Path | bytes) -> Any:
    return io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source


def _layout_text(pages: Any) -> str:
    chunks: list[str] = []
    for page in pages:
        try:
            raw = page.extract_text(layout=True) or ""
        except TypeError:
            raw = page.extract_text() or ""
        lines = [line.rstrip() for line in raw.splitlines() if line.strip()]
        chunks.append("\n".join(lines))
    return "\n".join(chunk for chunk in chunks if chunk).strip()


def _page_png(page: Any) -> bytes:
    rendered = page.to_image(resolution=IMAGE_RESOLUTION)
    buffer = io.BytesIO()
    rendered.original.save(buffer, format="PNG")
    return buffer.getvalue()
