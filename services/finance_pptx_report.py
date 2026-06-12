"""Renderizado PowerPoint del informe Finances (python-pptx + Kaleido)."""

from __future__ import annotations

import io
import threading
from typing import Any, Callable

from pptx import Presentation
from pptx.util import Inches, Pt

from services.finance_report_blocks import ReportBlock, build_finance_presentation_blocks

_SLIDE_WIDTH = Inches(13.333)
_SLIDE_HEIGHT = Inches(7.5)

ProgressCallback = Callable[[str], None]

# Tiempo máximo (s) para exportar una gráfica a PNG antes de saltarla.
_FIGURE_EXPORT_TIMEOUT_S = 45


def _report(progress: ProgressCallback | None, message: str) -> None:
    if progress is not None:
        try:
            progress(message)
        except Exception:
            pass


def _prepare_figure_for_export(fig: Any) -> Any:
    fig.update_layout(
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(color="#1A1A1A", size=11),
    )
    return fig


def figure_to_png_bytes(
    fig: Any,
    *,
    width: int = 1000,
    height: int = 450,
    timeout_s: int = _FIGURE_EXPORT_TIMEOUT_S,
) -> bytes | None:
    """
    Exporta figura Plotly a PNG (requiere Kaleido).

    Se ejecuta en un hilo daemon con timeout: si Kaleido se cuelga, devuelve
    ``None`` en vez de bloquear indefinidamente la generación del informe. Se usa
    un hilo daemon (no ``ThreadPoolExecutor``) para no bloquear al hacer join
    cuando el hilo subyacente queda colgado.
    """
    result: dict[str, bytes | None] = {"png": None}

    def _export() -> None:
        try:
            prepared = _prepare_figure_for_export(fig)
            result["png"] = prepared.to_image(
                format="png", width=width, height=height, scale=1
            )
        except Exception:
            result["png"] = None

    worker = threading.Thread(target=_export, daemon=True)
    worker.start()
    worker.join(timeout=timeout_s)
    return result["png"]


def _blank_slide(prs: Presentation):
    layout = prs.slide_layouts[6]
    return prs.slides.add_slide(layout)


def _add_title_text(
    slide,
    *,
    text: str,
    left: float,
    top: float,
    width: float,
    height: float,
    font_size: int,
    bold: bool = False,
) -> None:
    box = slide.shapes.add_textbox(
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    paragraph = box.text_frame.paragraphs[0]
    paragraph.text = text
    paragraph.font.size = Pt(font_size)
    paragraph.font.bold = bold


def _add_title_slide(prs: Presentation, title: str, subtitle: str) -> None:
    slide = _blank_slide(prs)
    _add_title_text(
        slide,
        text=title,
        left=0.6,
        top=2.4,
        width=12.0,
        height=1.0,
        font_size=32,
        bold=True,
    )
    if subtitle:
        _add_title_text(
            slide,
            text=subtitle,
            left=0.6,
            top=3.5,
            width=12.0,
            height=0.6,
            font_size=18,
        )


def _add_section_header(slide, title: str) -> None:
    _add_title_text(
        slide,
        text=title,
        left=0.5,
        top=0.25,
        width=12.0,
        height=0.5,
        font_size=22,
        bold=True,
    )


def _add_kpis_slide(prs: Presentation, section_title: str, kpis: list[tuple[str, str]]) -> None:
    slide = _blank_slide(prs)
    _add_section_header(slide, section_title)
    cols = 4
    card_w = 2.95
    card_h = 1.35
    start_left = 0.45
    start_top = 1.15
    gap_x = 0.2
    gap_y = 0.25

    for index, (label, value) in enumerate(kpis):
        row, col = divmod(index, cols)
        left = start_left + col * (card_w + gap_x)
        top = start_top + row * (card_h + gap_y)
        box = slide.shapes.add_textbox(
            Inches(left),
            Inches(top),
            Inches(card_w),
            Inches(card_h),
        )
        frame = box.text_frame
        frame.word_wrap = True
        label_p = frame.paragraphs[0]
        label_p.text = label
        label_p.font.size = Pt(10)
        value_p = frame.add_paragraph()
        value_p.text = str(value)
        value_p.font.size = Pt(20)
        value_p.font.bold = True


def _add_figure_slide(
    prs: Presentation,
    section_title: str,
    fig: Any,
    *,
    height_ratio: float,
) -> None:
    png_height = int(450 * height_ratio / 0.45)
    png = figure_to_png_bytes(fig, height=png_height)
    slide = _blank_slide(prs)
    _add_section_header(slide, section_title)
    if png is None:
        _add_title_text(
            slide,
            text="Chart unavailable (export timed out or kaleido missing).",
            left=0.6,
            top=2.0,
            width=10.0,
            height=0.5,
            font_size=14,
        )
        return
    picture_top = 1.05 if section_title else 0.4
    slide.shapes.add_picture(
        io.BytesIO(png),
        Inches(0.35),
        Inches(picture_top),
        width=Inches(12.6),
    )


def _add_note_slide(prs: Presentation, message: str) -> None:
    slide = _blank_slide(prs)
    _add_title_text(
        slide,
        text=str(message),
        left=0.8,
        top=3.0,
        width=11.0,
        height=1.0,
        font_size=16,
    )


def render_finance_pptx(
    blocks: list[ReportBlock],
    *,
    progress: ProgressCallback | None = None,
) -> bytes:
    """Renderiza bloques a bytes .pptx."""
    prs = Presentation()
    prs.slide_width = _SLIDE_WIDTH
    prs.slide_height = _SLIDE_HEIGHT

    title = "Financial Analysis"
    subtitle = ""
    for block in blocks:
        if block.kind == "title":
            title = str(block.payload)
        elif block.kind == "subtitle":
            subtitle = str(block.payload)
            break

    _add_title_slide(prs, title, subtitle)

    total_figures = sum(1 for block in blocks if block.kind == "figure")
    figure_index = 0
    current_section = ""
    for block in blocks:
        if block.kind in {"title", "subtitle", "page_break"}:
            continue
        if block.kind == "section":
            current_section = str(block.payload)
        elif block.kind == "kpis":
            _add_kpis_slide(prs, current_section, block.payload)
        elif block.kind == "figure":
            figure_index += 1
            _report(
                progress,
                f"Exporting chart {figure_index}/{total_figures}…",
            )
            _add_figure_slide(
                prs,
                current_section,
                block.payload,
                height_ratio=block.figure_height_ratio,
            )
        elif block.kind == "note":
            _add_note_slide(prs, str(block.payload))

    _report(progress, "Saving PowerPoint…")
    buffer = io.BytesIO()
    prs.save(buffer)
    return buffer.getvalue()


def build_finance_pptx_report(
    year: int,
    month: int,
    *,
    eng=None,
    summary: Any = None,
    progress: ProgressCallback | None = None,
) -> bytes:
    """Punto de entrada: datos → bloques → PowerPoint."""
    _report(progress, "Loading data…")
    blocks = build_finance_presentation_blocks(
        year,
        month,
        eng=eng,
        summary=summary,
        progress=progress,
    )
    return render_finance_pptx(blocks, progress=progress)
