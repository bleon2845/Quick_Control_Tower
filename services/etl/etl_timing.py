"""Utilidades compartidas para desglose de tiempos en scripts ETL."""

from __future__ import annotations


def format_seconds(seconds: float) -> str:
    return f"{seconds:.1f}s ({seconds / 60:.2f} min)"


def print_timing_breakdown(
    title: str,
    timings: dict[str, float],
    phases: tuple[tuple[str, str], ...],
) -> None:
    total = timings.get("total", 0.0)
    print(f"\n=== Desglose tiempos {title} ===", flush=True)
    for key, label in phases:
        value = timings.get(key, 0.0)
        pct = (value / total * 100.0) if total > 0 else 0.0
        print(f"  {label}: {format_seconds(value)} ({pct:.0f}%)", flush=True)
    print(f"  TOTAL: {format_seconds(total)}", flush=True)
