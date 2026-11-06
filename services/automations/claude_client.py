"""Cliente de Claude con salida JSON validada por Pydantic."""

from __future__ import annotations

import base64
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from services.secrets_env import get_config_value, require_config

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = "claude-sonnet-4-6"
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = 1.0

# Nombres de error del SDK que justifican reintento, sin importar anthropic en las pruebas.
_RETRYABLE_ERROR_NAMES = frozenset(
    {
        "APIConnectionError",
        "APITimeoutError",
        "RateLimitError",
        "InternalServerError",
    }
)


class ClaudeRequestError(RuntimeError):
    """La API de Claude no respondió después de los reintentos."""


class ClaudeResponseError(RuntimeError):
    """La respuesta no trae un objeto del esquema pedido."""


@dataclass(frozen=True)
class ClaudeUsage:
    model: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class ClaudeJsonResult(Generic[T]):
    output: T
    usage: ClaudeUsage


def load_prompt(path: Path) -> str:
    """Lee un prompt desde un archivo .md. El texto no vive en el código."""
    if not path.is_file():
        raise FileNotFoundError(f"Prompt no encontrado: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"El prompt está vacío: {path}")
    return text


def resolve_model() -> str:
    configured = get_config_value("ANTHROPIC_MODEL", default=DEFAULT_MODEL)
    return configured or DEFAULT_MODEL


class ClaudeClient:
    """Llama a messages.parse y reintenta solo fallos transitorios de red."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        max_attempts: int = _MAX_ATTEMPTS,
        backoff_seconds: float = _BACKOFF_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
        parse: Callable[..., Any] | None = None,
    ) -> None:
        resolved_key = api_key if api_key is not None else require_config("ANTHROPIC_API_KEY")
        if not resolved_key.strip():
            raise RuntimeError(
                "ANTHROPIC_API_KEY está vacío. Defínalo en el entorno o en .env."
            )
        self._api_key = resolved_key
        self.model = model or resolve_model()
        self._max_attempts = max_attempts
        self._backoff_seconds = backoff_seconds
        self._sleep = sleep
        self._parse = parse

    def complete_json(
        self,
        *,
        prompt: str,
        output_model: type[T],
        max_tokens: int = 256,
        images: Sequence[bytes] | None = None,
    ) -> ClaudeJsonResult[T]:
        if not prompt.strip():
            raise ValueError("El prompt está vacío.")

        content = _message_content(prompt, images)
        parse = self._parse or self._default_parse
        last_error: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                message = parse(
                    model=self.model,
                    max_tokens=max_tokens,
                    messages=[{"role": "user", "content": content}],
                    output_format=output_model,
                )
            except ClaudeResponseError:
                raise
            except Exception as error:
                if not _is_retryable(error) or attempt >= self._max_attempts:
                    if _is_retryable(error):
                        raise ClaudeRequestError(
                            "Claude no respondió después de los reintentos."
                        ) from error
                    raise
                last_error = error
                self._sleep(self._backoff_seconds * attempt)
                continue

            parsed = getattr(message, "parsed_output", None)
            if not isinstance(parsed, output_model):
                raise ClaudeResponseError(
                    "Claude no devolvió un objeto del esquema pedido."
                )
            return ClaudeJsonResult(
                output=parsed,
                usage=_usage_from_message(message, self.model),
            )

        raise ClaudeRequestError(
            "Claude no respondió después de los reintentos."
        ) from last_error

    def _default_parse(self, **kwargs: Any) -> Any:
        import anthropic

        client = anthropic.Anthropic(api_key=self._api_key)
        return client.messages.parse(**kwargs)


def estimate_cost_usd(
    usage: ClaudeUsage,
    *,
    input_usd_per_million: str | None = None,
    output_usd_per_million: str | None = None,
) -> Decimal | None:
    """Estima el costo con tarifas por millón de tokens. Sin tarifas, no inventa un precio."""
    if input_usd_per_million is None:
        input_usd_per_million = get_config_value("ANTHROPIC_INPUT_USD_PER_MILLION")
    if output_usd_per_million is None:
        output_usd_per_million = get_config_value("ANTHROPIC_OUTPUT_USD_PER_MILLION")
    input_rate = _usd_rate(input_usd_per_million)
    output_rate = _usd_rate(output_usd_per_million)
    if input_rate is None or output_rate is None:
        return None
    cost = (
        Decimal(usage.input_tokens) * input_rate
        + Decimal(usage.output_tokens) * output_rate
    ) / Decimal(1_000_000)
    return cost.quantize(Decimal("0.000001"))


def _usd_rate(raw: str | None) -> Decimal | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        rate = Decimal(str(raw).strip())
    except InvalidOperation:
        return None
    if rate < 0:
        return None
    return rate


def _message_content(prompt: str, images: Sequence[bytes] | None) -> str | list[dict[str, Any]]:
    if not images:
        return prompt
    blocks: list[dict[str, Any]] = []
    for image in images:
        blocks.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": base64.b64encode(image).decode("ascii"),
                },
            }
        )
    blocks.append({"type": "text", "text": prompt})
    return blocks


def _is_retryable(error: Exception) -> bool:
    if type(error).__name__ in _RETRYABLE_ERROR_NAMES:
        return True
    status = getattr(error, "status_code", None)
    if status == 429:
        return True
    return isinstance(status, int) and status >= 500


def _usage_from_message(message: Any, fallback_model: str) -> ClaudeUsage:
    usage = getattr(message, "usage", None)
    model = getattr(message, "model", None) or fallback_model
    return ClaudeUsage(
        model=str(model),
        input_tokens=_token_count(usage, "input_tokens"),
        output_tokens=_token_count(usage, "output_tokens"),
    )


def _token_count(usage: Any, field: str) -> int:
    raw = getattr(usage, field, 0) if usage is not None else 0
    try:
        return int(raw or 0)
    except (TypeError, ValueError):
        return 0
