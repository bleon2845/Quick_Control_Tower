"""Lee un PDF local y clasifica el tamaño del contenedor (20 o 40)."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from services.automations.claude_client import (
    ClaudeClient,
    estimate_cost_usd,
    load_prompt,
)
from services.automations.container_size.decision import (
    NEEDS_REVIEW,
    ContainerSizeExtraction,
    clean_extraction,
    fill_missing_packages,
    review_issues,
    review_status,
)
from services.automations.container_size.pdf_reader import read_pdf_content
from services.automations.container_size.store import (
    DUPLICATE,
    ERROR,
    ContainerSizeRecord,
    DuplicateContainerSize,
    NewRun,
)

PROMPT_PATH = Path(__file__).with_name("prompt.md")
MAX_DOCUMENT_CHARS = 20_000
MAX_OUTPUT_TOKENS = 512

# Datos del documento que se guardan junto al tamaño.
DETAIL_FIELDS = (
    "origin_port",
    "origin_city",
    "origin_country",
    "destination_port",
    "destination_city",
    "destination_country",
    "package_count",
    "package_type",
)


@dataclass(frozen=True)
class ContainerSizeOutcome:
    source_sha256: str
    source_name: str
    container_size: str | None
    confidence: float | None
    review_status: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: Decimal | None
    duplicate: bool
    origin_port: str | None = None
    origin_city: str | None = None
    origin_country: str | None = None
    destination_port: str | None = None
    destination_city: str | None = None
    destination_country: str | None = None
    package_count: int | None = None
    package_type: str | None = None
    review_issues: tuple[str, ...] = ()

    def details(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in DETAIL_FIELDS}


class ContainerSizeStore(Protocol):
    def find_by_hash(self, source_sha256: str) -> ContainerSizeRecord | None: ...

    def insert(self, record: ContainerSizeRecord, run: NewRun) -> int: ...

    def insert_run(self, run: NewRun) -> int: ...


def extract_container_size(
    path: Path,
    *,
    client: ClaudeClient,
) -> ContainerSizeOutcome:
    """Clasifica el PDF. No escribe en la base de datos."""
    source_name = path.name
    source_sha256 = _sha256(path)
    content = read_pdf_content(path)
    if not content.text and not content.images:
        return ContainerSizeOutcome(
            source_sha256=source_sha256,
            source_name=source_name,
            container_size=None,
            confidence=0.0,
            review_status=NEEDS_REVIEW,
            input_tokens=0,
            output_tokens=0,
            estimated_cost_usd=None,
            duplicate=False,
        )

    template = load_prompt(PROMPT_PATH)
    prompt = _user_prompt(template, content.text)
    result = client.complete_json(
        prompt=prompt,
        output_model=ContainerSizeExtraction,
        max_tokens=MAX_OUTPUT_TOKENS,
        images=content.images or None,
    )
    extraction = fill_missing_packages(clean_extraction(result.output), content.text)
    return ContainerSizeOutcome(
        source_sha256=source_sha256,
        source_name=source_name,
        container_size=extraction.container_size,
        confidence=extraction.confidence,
        review_status=review_status(extraction),
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        estimated_cost_usd=estimate_cost_usd(result.usage),
        duplicate=False,
        review_issues=tuple(review_issues(extraction)),
        **{name: getattr(extraction, name) for name in DETAIL_FIELDS},
    )


def run_container_size(
    path: Path,
    *,
    client: ClaudeClient,
    store: ContainerSizeStore,
    triggered_by: str = "manual",
) -> ContainerSizeOutcome:
    """Clasifica el PDF, evita duplicados y guarda la ejecución."""
    started = time.perf_counter()
    source_name = path.name
    source_sha256 = _sha256(path)
    existing = store.find_by_hash(source_sha256)
    if existing is not None:
        outcome = _from_record(existing, duplicate=True)
        store.insert_run(
            _run_from_outcome(outcome, duration_ms=_elapsed_ms(started), triggered_by=triggered_by)
        )
        return outcome

    try:
        outcome = extract_container_size(path, client=client)
    except Exception as error:
        store.insert_run(
            NewRun(
                status=ERROR,
                source_name=source_name,
                output={"source_sha256": source_sha256},
                error_message=_safe_error(error),
                duration_ms=_elapsed_ms(started),
                input_tokens=0,
                output_tokens=0,
                estimated_cost_usd=None,
                triggered_by=triggered_by,
            )
        )
        raise

    record = ContainerSizeRecord(
        source_sha256=outcome.source_sha256,
        source_name=outcome.source_name,
        container_size=outcome.container_size,
        confidence=outcome.confidence if outcome.confidence is not None else 0.0,
        review_status=outcome.review_status,
        **outcome.details(),
    )
    try:
        store.insert(
            record,
            _run_from_outcome(outcome, duration_ms=_elapsed_ms(started), triggered_by=triggered_by),
        )
    except DuplicateContainerSize:
        existing = store.find_by_hash(source_sha256)
        if existing is None:
            raise
        outcome = _from_record(existing, duplicate=True)
        store.insert_run(
            _run_from_outcome(outcome, duration_ms=_elapsed_ms(started), triggered_by=triggered_by)
        )
        return outcome
    return outcome


def _from_record(record: ContainerSizeRecord, *, duplicate: bool) -> ContainerSizeOutcome:
    return ContainerSizeOutcome(
        source_sha256=record.source_sha256,
        source_name=record.source_name,
        container_size=record.container_size,
        confidence=record.confidence,
        review_status=record.review_status,
        input_tokens=0,
        output_tokens=0,
        estimated_cost_usd=None,
        duplicate=duplicate,
        **{name: getattr(record, name) for name in DETAIL_FIELDS},
    )


def _run_from_outcome(
    outcome: ContainerSizeOutcome,
    *,
    duration_ms: int,
    triggered_by: str,
) -> NewRun:
    status = DUPLICATE if outcome.duplicate else outcome.review_status
    return NewRun(
        status=status,
        source_name=outcome.source_name,
        output={
            "source_sha256": outcome.source_sha256,
            "container_size": outcome.container_size,
            "confidence": outcome.confidence,
            "review_status": outcome.review_status,
            "review_issues": list(outcome.review_issues),
            **outcome.details(),
        },
        error_message=None,
        duration_ms=duration_ms,
        input_tokens=outcome.input_tokens,
        output_tokens=outcome.output_tokens,
        estimated_cost_usd=outcome.estimated_cost_usd,
        triggered_by=triggered_by,
    )


def _user_prompt(template: str, document_text: str) -> str:
    if not document_text:
        return template
    clipped = document_text[:MAX_DOCUMENT_CHARS]
    return f"{template}\n\nDOCUMENTO\n{clipped}"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _safe_error(error: Exception) -> str:
    message = str(error).splitlines()[0].strip() if str(error).strip() else type(error).__name__
    return message[:300]
