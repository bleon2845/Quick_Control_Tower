"""Structured errors for the Finance Analysis pipeline."""

from __future__ import annotations

from typing import Any


class FinanceAnalysisPipelineError(Exception):
    """Raised when Analysis fails after persisting partial pipeline state."""

    def __init__(
        self,
        message: str,
        *,
        step_key: str,
        step_label: str,
        pipeline: dict[str, Any],
        hint: str | None = None,
        diagnostics: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.step_key = step_key
        self.step_label = step_label
        self.pipeline = pipeline
        self.hint = hint
        self.diagnostics = diagnostics or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "message": str(self),
            "stepKey": self.step_key,
            "stepLabel": self.step_label,
            "hint": self.hint,
            "diagnostics": self.diagnostics,
            "pipeline": self.pipeline,
        }


def humanize_analysis_error(error: Exception) -> tuple[str, str | None]:
    """Map low-level Python errors to operator-friendly text."""
    text = str(error).strip()
    if text == "could not convert string to float: ''":
        return (
            "Hay valores numéricos vacíos en Primus (BillTo Amount), BI Smart (Precio Total) "
            "o en la tabla budget.",
            "Revise shipments_primus / archivo Primus, bi_smart_services_report_all y budget.",
        )
    if "could not convert string to float" in text:
        return (
            f"Valor numérico inválido en los datos de análisis: {text}",
            "Busque celdas vacías o texto en columnas de monto (Precio Total, Amount, budget).",
        )
    return text, None
