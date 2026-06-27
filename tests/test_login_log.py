"""Tests for login audit log helpers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from services import login_log


def test_record_login_event_executes_insert() -> None:
    mock_conn = MagicMock()
    mock_engine = MagicMock()
    mock_engine.begin.return_value.__enter__ = MagicMock(return_value=mock_conn)
    mock_engine.begin.return_value.__exit__ = MagicMock(return_value=False)

    login_log.record_login_event(
        event_type="login_success",
        email="User@Example.com",
        user_id=1,
        ip_address="192.168.1.10",
        user_agent="TestAgent",
        eng=mock_engine,
    )

    mock_conn.execute.assert_called_once()
    call_args = mock_conn.execute.call_args
    params = call_args[0][1]
    assert params["email"] == "user@example.com"
    assert params["event_type"] == "login_success"
    assert params["user_id"] == 1


def test_list_recent_logins_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_conn = MagicMock()
    mock_conn.execute.return_value.mappings.return_value.all.return_value = []
    mock_engine = MagicMock()
    mock_engine.connect.return_value.__enter__ = MagicMock(return_value=mock_conn)
    mock_engine.connect.return_value.__exit__ = MagicMock(return_value=False)

    with patch.object(login_log, "engine", mock_engine):
        rows = login_log.list_recent_logins(limit=10)
    assert rows == []
