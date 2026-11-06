"""Comprueba que la API de Claude responde con el esquema esperado."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from services.automations.claude_client import ClaudeClient, ClaudeJsonResult, load_prompt

PROMPT_PATH = Path(__file__).with_name("prompt.md")


class ConnectionCheck(BaseModel):
    ok: bool
    echo: str


def run_connection_check(
    client: ClaudeClient | None = None,
) -> ClaudeJsonResult[ConnectionCheck]:
    prompt = load_prompt(PROMPT_PATH)
    claude = client or ClaudeClient()
    return claude.complete_json(
        prompt=prompt,
        output_model=ConnectionCheck,
        max_tokens=64,
    )
