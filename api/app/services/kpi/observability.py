"""KPI observability — rolling latency samples + cache hit/miss counters."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Literal

CacheLayer = Literal["response", "dataframe"]
RequestSection = Literal["summary", "charts", "tables_meta", "stream", "other"]

_MAX_SAMPLES = 500
_lock = threading.Lock()


@dataclass
class _MetricsState:
    response_hits: int = 0
    response_misses: int = 0
    dataframe_hits: int = 0
    dataframe_misses: int = 0
    latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=_MAX_SAMPLES))
    section_latencies: dict[str, deque[float]] = field(
        default_factory=lambda: {
            "summary": deque(maxlen=_MAX_SAMPLES),
            "charts": deque(maxlen=_MAX_SAMPLES),
            "tables_meta": deque(maxlen=_MAX_SAMPLES),
            "stream": deque(maxlen=_MAX_SAMPLES),
        }
    )


_state = _MetricsState()


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    sorted_vals = sorted(values)
    idx = min(len(sorted_vals) - 1, int(len(sorted_vals) * pct / 100))
    return round(sorted_vals[idx], 2)


def record_cache_access(*, layer: CacheLayer, hit: bool) -> None:
    with _lock:
        if layer == "response":
            if hit:
                _state.response_hits += 1
            else:
                _state.response_misses += 1
        else:
            if hit:
                _state.dataframe_hits += 1
            else:
                _state.dataframe_misses += 1


def record_latency_ms(duration_ms: float, *, section: RequestSection = "other") -> None:
    with _lock:
        _state.latencies_ms.append(duration_ms)
        bucket = _state.section_latencies.get(section)
        if bucket is not None:
            bucket.append(duration_ms)


def snapshot_metrics() -> dict:
    with _lock:
        all_lat = list(_state.latencies_ms)
        response_total = _state.response_hits + _state.response_misses
        dataframe_total = _state.dataframe_hits + _state.dataframe_misses
        sections = {
            name: {
                "count": len(samples),
                "p95_ms": _percentile(list(samples), 95),
            }
            for name, samples in _state.section_latencies.items()
            if samples
        }
        return {
            "timestamp": time.time(),
            "latency_ms": {
                "count": len(all_lat),
                "p50_ms": _percentile(all_lat, 50),
                "p95_ms": _percentile(all_lat, 95),
                "p99_ms": _percentile(all_lat, 99),
            },
            "cache": {
                "response": {
                    "hits": _state.response_hits,
                    "misses": _state.response_misses,
                    "hit_rate": round(_state.response_hits / response_total, 4)
                    if response_total
                    else None,
                },
                "dataframe": {
                    "hits": _state.dataframe_hits,
                    "misses": _state.dataframe_misses,
                    "hit_rate": round(_state.dataframe_hits / dataframe_total, 4)
                    if dataframe_total
                    else None,
                },
            },
            "sections": sections,
        }
