"""Pruebas del cliente Claude. No llaman a la API."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from services.automations.claude_client import (
    DEFAULT_MODEL,
    ClaudeClient,
    ClaudeRequestError,
    ClaudeResponseError,
    load_prompt,
    resolve_model,
)
from services.automations.connection_check import PROMPT_PATH, run_connection_check
from services.automations.connection_check import ConnectionCheck


class _Sample(BaseModel):
    ok: bool
    echo: str


class _Usage:
    def __init__(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class _Message:
    def __init__(self, output: BaseModel) -> None:
        self.parsed_output = output
        self.usage = _Usage(12, 3)
        self.model = "claude-test"


class _HttpError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


def test_load_prompt_reads_connection_check() -> None:
    text = load_prompt(PROMPT_PATH)
    assert "ready" in text


def test_load_prompt_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt(tmp_path / "missing.md")


def test_load_prompt_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_text("   \n", encoding="utf-8")
    with pytest.raises(ValueError, match="vacío"):
        load_prompt(path)


def test_blank_api_key_is_rejected() -> None:
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ClaudeClient(api_key="  ")


def test_model_defaults_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    with patch(
        "services.automations.claude_client.get_config_value",
        return_value=None,
    ):
        assert resolve_model() == DEFAULT_MODEL
        client = ClaudeClient(api_key="test-key", model=None)
    assert client.model == DEFAULT_MODEL


def test_model_comes_from_configuration() -> None:
    with patch(
        "services.automations.claude_client.get_config_value",
        return_value="claude-configured",
    ):
        client = ClaudeClient(api_key="test-key")
    assert client.model == "claude-configured"


def test_complete_json_returns_parsed_output_and_usage() -> None:
    def parse(**kwargs: Any) -> _Message:
        assert kwargs["output_format"] is _Sample
        assert kwargs["model"] == "claude-test"
        return _Message(_Sample(ok=True, echo="ready"))

    client = ClaudeClient(api_key="test-key", model="claude-test", parse=parse)
    result = client.complete_json(prompt="hola", output_model=_Sample)

    assert result.output.echo == "ready"
    assert result.usage.input_tokens == 12
    assert result.usage.output_tokens == 3
    assert result.usage.model == "claude-test"


def test_complete_json_rejects_empty_prompt() -> None:
    client = ClaudeClient(api_key="test-key", model="claude-test", parse=lambda **_: None)
    with pytest.raises(ValueError, match="vacío"):
        client.complete_json(prompt="  ", output_model=_Sample)


def test_complete_json_retries_server_error() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def parse(**kwargs: Any) -> _Message:
        calls["n"] += 1
        if calls["n"] == 1:
            raise _HttpError(503)
        return _Message(_Sample(ok=True, echo="ready"))

    client = ClaudeClient(
        api_key="test-key",
        model="claude-test",
        parse=parse,
        sleep=sleeps.append,
    )
    result = client.complete_json(prompt="hola", output_model=_Sample)

    assert result.output.ok is True
    assert calls["n"] == 2
    assert sleeps == [1.0]


def test_complete_json_does_not_retry_client_error() -> None:
    calls = {"n": 0}

    def parse(**kwargs: Any) -> _Message:
        calls["n"] += 1
        raise _HttpError(400)

    client = ClaudeClient(
        api_key="test-key",
        model="claude-test",
        parse=parse,
        sleep=lambda _seconds: None,
    )
    with pytest.raises(_HttpError):
        client.complete_json(prompt="hola", output_model=_Sample)
    assert calls["n"] == 1


def test_complete_json_raises_after_retries() -> None:
    def parse(**kwargs: Any) -> _Message:
        raise _HttpError(503)

    client = ClaudeClient(
        api_key="test-key",
        model="claude-test",
        max_attempts=2,
        parse=parse,
        sleep=lambda _seconds: None,
    )
    with pytest.raises(ClaudeRequestError):
        client.complete_json(prompt="hola", output_model=_Sample)


def test_missing_parsed_output_is_not_retried() -> None:
    calls = {"n": 0}

    def parse(**kwargs: Any) -> Any:
        calls["n"] += 1
        return type("Empty", (), {"parsed_output": None, "usage": None, "model": "x"})()

    client = ClaudeClient(api_key="test-key", model="claude-test", parse=parse)
    with pytest.raises(ClaudeResponseError):
        client.complete_json(prompt="hola", output_model=_Sample)
    assert calls["n"] == 1


def test_run_connection_check_uses_prompt_file() -> None:
    seen: dict[str, str] = {}

    def parse(**kwargs: Any) -> _Message:
        seen["prompt"] = kwargs["messages"][0]["content"]
        return _Message(ConnectionCheck(ok=True, echo="ready"))

    client = ClaudeClient(api_key="test-key", model="claude-test", parse=parse)
    result = run_connection_check(client)

    assert seen["prompt"] == load_prompt(PROMPT_PATH)
    assert result.output.echo == "ready"


def test_complete_json_sends_png_images() -> None:
    seen: dict[str, object] = {}

    def parse(**kwargs: Any) -> _Message:
        seen["content"] = kwargs["messages"][0]["content"]
        return _Message(_Sample(ok=True, echo="ready"))

    client = ClaudeClient(api_key="test-key", model="claude-test", parse=parse)
    client.complete_json(prompt="mira", output_model=_Sample, images=[b"\x89PNG"])

    content = seen["content"]
    assert isinstance(content, list)
    assert content[0]["type"] == "image"
    assert content[0]["source"]["media_type"] == "image/png"
    assert content[1] == {"type": "text", "text": "mira"}


def test_estimate_cost_uses_rates_per_million() -> None:
    from decimal import Decimal

    from services.automations.claude_client import ClaudeUsage, estimate_cost_usd

    usage = ClaudeUsage(model="claude-test", input_tokens=1_000_000, output_tokens=1_000_000)
    cost = estimate_cost_usd(
        usage,
        input_usd_per_million="3",
        output_usd_per_million="15",
    )
    assert cost == Decimal("18.000000")


def test_estimate_cost_without_rates_is_empty() -> None:
    from services.automations.claude_client import ClaudeUsage, estimate_cost_usd

    usage = ClaudeUsage(model="claude-test", input_tokens=10, output_tokens=2)
    with patch(
        "services.automations.claude_client.get_config_value",
        return_value=None,
    ):
        assert estimate_cost_usd(usage) is None
