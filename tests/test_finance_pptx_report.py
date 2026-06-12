"""Tests del informe PowerPoint Finances."""

from __future__ import annotations

import time

import pandas as pd
import pytest

from services.finance_pptx_report import figure_to_png_bytes, render_finance_pptx
from services.finance_report_blocks import (
    ReportBlock,
    build_finance_presentation_blocks,
)


class _HangingFigure:
    """Figura falsa cuyo ``to_image`` se cuelga, para validar el timeout."""

    def update_layout(self, *_args, **_kwargs):
        return self

    def to_image(self, *_args, **_kwargs):
        time.sleep(30)
        return b"never"


def test_figure_to_png_bytes_times_out_without_hanging() -> None:
    start = time.monotonic()
    result = figure_to_png_bytes(_HangingFigure(), timeout_s=1)
    elapsed = time.monotonic() - start
    assert result is None
    assert elapsed < 5


def test_build_finance_presentation_blocks_structure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_validation = type(
        "Validation",
        (),
        {"matrix": pd.DataFrame()},
    )()

    monkeypatch.setattr(
        "services.finance_report_blocks.build_services_summary_from_database",
        lambda **_: empty_validation,
    )
    monkeypatch.setattr(
        "services.finance_report_blocks.compute_month_business_metrics",
        lambda *_args, **_kwargs: type(
            "Metrics",
            (),
            {"work_days": 20, "cutoff_days": 15},
        )(),
    )
    monkeypatch.setattr(
        "services.finance_report_blocks.build_ytd_executed_by_bl",
        lambda *_args, **_kwargs: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "services.finance_report_blocks.build_commercial_ytd_by_bdm",
        lambda *_args, **_kwargs: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "services.finance_report_blocks.load_customer_summary_source",
        lambda: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "services.finance_report_blocks.load_quotes_consolidated_long",
        lambda **_: pd.DataFrame(),
    )

    blocks = build_finance_presentation_blocks(2026, 5)
    kinds = {block.kind for block in blocks}
    assert "title" in kinds
    assert "table" not in kinds


def test_render_finance_pptx_returns_pptx_bytes() -> None:
    blocks = [
        ReportBlock("title", "Financial Analysis"),
        ReportBlock("subtitle", "May 2026"),
        ReportBlock("section", "BUDGET COMPLIANCE"),
        ReportBlock(
            "kpis",
            [("TOTAL BUDGET", "1,000"), ("COMPL. %", "95.00%")],
        ),
    ]
    pptx_bytes = render_finance_pptx(blocks)
    assert pptx_bytes[:2] == b"PK"
    assert len(pptx_bytes) > 5000
