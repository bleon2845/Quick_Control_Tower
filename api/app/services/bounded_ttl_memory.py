"""In-process TTL + LRU store used when Redis is unavailable."""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict

_DEFAULT_MAX_ENTRIES = 32
_MAX_ENTRIES_CAP = 128


def parse_max_entries(
    raw: str | None,
    *,
    default: int = _DEFAULT_MAX_ENTRIES,
    cap: int = _MAX_ENTRIES_CAP,
) -> int:
    try:
        value = int(raw) if raw is not None and str(raw).strip() else default
    except (TypeError, ValueError):
        value = default
    return max(1, min(value, cap))


JSON_MEMORY_MAX_ENTRIES = parse_max_entries(os.getenv("QCT_JSON_MEMORY_CACHE_MAX_ENTRIES"))


class BoundedTtlMemory:
    """String payloads keyed by cache id. Evicts expired entries on every access."""

    def __init__(self, max_entries: int = JSON_MEMORY_MAX_ENTRIES) -> None:
        self.max_entries = max_entries
        self._store: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._lock = threading.Lock()

    def _evict_expired(self, now: float) -> None:
        expired = [key for key, (expires_at, _) in self._store.items() if now >= expires_at]
        for key in expired:
            self._store.pop(key, None)

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            entry = self._store.get(key)
            if entry is None:
                return None
            self._store.move_to_end(key)
            return entry[1]

    def set(self, key: str, raw: str, *, ttl: int) -> None:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            self._store[key] = (now + ttl, raw)
            self._store.move_to_end(key)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def clear(self, prefix: str | None = None) -> None:
        with self._lock:
            if not prefix:
                self._store.clear()
                return
            for key in list(self._store):
                if key.startswith(prefix):
                    self._store.pop(key, None)

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._store
