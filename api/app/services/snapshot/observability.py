"""Snapshot hit/miss metrics."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

_lock = threading.Lock()


@dataclass
class _SnapshotMetrics:
    hits: int = 0
    misses: int = 0
    stale: int = 0
    build_duration_ms: dict[str, float] = field(default_factory=dict)


_state = _SnapshotMetrics()


def record_snapshot_access(*, module: str, hit: bool, stale: bool = False) -> None:
    with _lock:
        if hit:
            _state.hits += 1
        else:
            _state.misses += 1
        if stale:
            _state.stale += 1


def record_snapshot_build_duration(*, module: str, duration_ms: float) -> None:
    with _lock:
        _state.build_duration_ms[module] = round(duration_ms, 2)


def snapshot_metrics() -> dict:
    with _lock:
        total = _state.hits + _state.misses
        return {
            "timestamp": time.time(),
            "hits": _state.hits,
            "misses": _state.misses,
            "stale": _state.stale,
            "hit_rate": round(_state.hits / total, 4) if total else None,
            "last_build_duration_ms": dict(_state.build_duration_ms),
        }
