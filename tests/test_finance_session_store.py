"""Finance upload sessions: Redis is source of truth across API vs worker."""

from __future__ import annotations

import pickle

import pandas as pd

from api.app.services.finance.session_store import (
    FinanceUploadSession,
    clear_system_file_uploads,
    get_session,
    reset_session_store_for_tests,
    save_session,
)
from api.app.services.finance.upload_service import build_uploads_status


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}

    def ping(self) -> bool:
        return True

    def get(self, key: str) -> bytes | None:
        return self.data.get(key)

    def setex(self, key: str, _ttl: int, value: bytes) -> None:
        self.data[key] = value


def setup_function() -> None:
    reset_session_store_for_tests()


def teardown_function() -> None:
    reset_session_store_for_tests()


def test_status_poll_does_not_hide_worker_session(monkeypatch) -> None:
    redis = _FakeRedis()
    monkeypatch.setattr(
        "api.app.services.finance.session_store._get_redis",
        lambda: redis,
    )

    monkeypatch.setattr(
        "api.app.services.finance.upload_service.finance_table_has_rows",
        lambda _table: False,
    )
    monkeypatch.setattr(
        "api.app.services.finance.upload_service.finance_db_has_view_data",
        lambda: False,
    )

    stale = get_session(9)
    assert stale.blue_jay is None

    worker_session = FinanceUploadSession(
        blue_jay=pd.DataFrame({"Amount": [1.0]}),
    )
    redis.setex(
        "qct:finance:session:9",
        1,
        pickle.dumps(worker_session),
    )

    status = build_uploads_status(9)
    assert status["blueJay"]["loaded"] is True
    assert status["blueJay"]["rows"] == 1

    saved = pickle.loads(redis.get("qct:finance:session:9"))
    assert saved.blue_jay is not None
    assert len(saved.blue_jay) == 1


def test_save_session_round_trip_via_redis(monkeypatch) -> None:
    redis = _FakeRedis()
    monkeypatch.setattr(
        "api.app.services.finance.session_store._get_redis",
        lambda: redis,
    )

    session = get_session(3)
    session.blue_jay = pd.DataFrame({"Amount": [10.0, 20.0]})
    save_session(3)

    reset_session_store_for_tests()
    monkeypatch.setattr(
        "api.app.services.finance.session_store._get_redis",
        lambda: redis,
    )

    loaded = get_session(3)
    assert loaded.blue_jay is not None
    assert len(loaded.blue_jay) == 2


def test_clear_system_file_uploads_drops_register_files() -> None:
    session = FinanceUploadSession(
        blue_jay=pd.DataFrame({"Amount": [1.0]}),
        quick_logistics=pd.DataFrame({"Amount": [2.0]}),
        primus=pd.DataFrame({"BOL#": ["1"]}),
        last_pipeline={"ok": True},
    )
    clear_system_file_uploads(session)
    assert session.blue_jay is None
    assert session.quick_logistics is None
    assert session.primus is None
    assert session.last_pipeline == {"ok": True}
