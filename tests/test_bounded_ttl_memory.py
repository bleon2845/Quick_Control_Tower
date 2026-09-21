from api.app.services.bounded_ttl_memory import BoundedTtlMemory


def test_lru_evicts_oldest_when_over_max() -> None:
    store = BoundedTtlMemory(max_entries=3)
    store.set("a", "1", ttl=60)
    store.set("b", "2", ttl=60)
    store.set("c", "3", ttl=60)
    store.set("d", "4", ttl=60)
    assert "a" not in store
    assert store.get("d") == "4"
    assert len(store) == 3


def test_lru_keeps_recently_used_entry() -> None:
    store = BoundedTtlMemory(max_entries=3)
    store.set("a", "1", ttl=60)
    store.set("b", "2", ttl=60)
    store.set("c", "3", ttl=60)
    assert store.get("a") == "1"
    store.set("d", "4", ttl=60)
    assert "b" not in store
    assert store.get("a") == "1"


def test_expired_entries_are_purged_on_unrelated_get() -> None:
    store = BoundedTtlMemory(max_entries=8)
    store.set("old", "1", ttl=60)
    store.set("fresh", "2", ttl=60)
    expires_at, raw = store._store["old"]
    store._store["old"] = (expires_at - 120, raw)
    assert store.get("fresh") == "2"
    assert "old" not in store
    assert store.get("old") is None


def test_clear_by_prefix() -> None:
    store = BoundedTtlMemory(max_entries=8)
    store.set("kpi:outbound:a", "1", ttl=60)
    store.set("kpi:inbound:b", "2", ttl=60)
    store.clear(prefix="kpi:outbound:")
    assert "kpi:outbound:a" not in store
    assert store.get("kpi:inbound:b") == "2"
