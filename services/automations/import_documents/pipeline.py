"""Procesa los correos "DOCUMENTOS IMPORTACIÓN" del buzón, paso a paso.

1. asn_extraction      ASN del asunto (código).
2. asn_validation      cada ASN debe existir en Mintsoft; si falta uno, el correo se detiene.
3. document_selection  BL entre los PDF (nombre, luego texto; sin IA).
4. extraction          lectura de cada BL con Claude (con detección de duplicados por SHA-256).
5. asn_assignment      cada ASN con su BL; lo que no se asocia queda en revisión.
6. save                correo + filas por ASN en una transacción.

Si un paso falla, el correo queda ``failed`` con el paso y el motivo. Se reintenta en la
siguiente ejecución solo si el fallo puede resolverse con el tiempo (``RETRYABLE_STEPS``):
por ejemplo, cuando el ASN ya se sincronizó desde Mintsoft. Un correo sin ASN en el asunto o
sin BL adjunto no cambia, así que no se reintenta.

Las respuestas ("RE: ...") sin PDF se ignoran: son conversación, no documentos.
"""

from __future__ import annotations

import logging
import re
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from services.automations.container_size.document_selection import select_bills_of_lading
from services.automations.container_size.pdf_reader import read_pdf_text
from services.automations.import_documents.matching import DocumentRef, assign_documents
from services.automations.import_documents.mintsoft import AsnLookup
from services.automations.import_documents.store import (
    MAIL_FAILED,
    MAIL_NEEDS_REVIEW,
    MAIL_PROCESSED,
    AsnRow,
    BatchRun,
    ImportStore,
    MailRecord,
)
from services.automations.mail.inbox import MailAttachment, MailMessage, find_messages_with_pdf

logger = logging.getLogger(__name__)

DEFAULT_SUBJECT = "DOCUMENTOS IMPORTACIÓN"
DEFAULT_LOOKBACK_DAYS = 14

STEP_ASN_EXTRACTION = "asn_extraction"
STEP_ASN_VALIDATION = "asn_validation"
STEP_DOCUMENT_SELECTION = "document_selection"
STEP_EXTRACTION = "extraction"
STEP_SAVE = "save"

# Fallos que pueden resolverse solos (sincronización de Mintsoft, red, Claude, base de datos).
RETRYABLE_STEPS = frozenset({STEP_ASN_VALIDATION, STEP_EXTRACTION, STEP_SAVE})

_REPLY_PREFIX = re.compile(r"^\s*(RE|RES|AW)\s*:", re.IGNORECASE)

ACCEPTED = "accepted"
NEEDS_REVIEW = "needs_review"

# (nombre del archivo, contenido) → resultado de container_size (ContainerSizeOutcome).
Extractor = Callable[[str, bytes], Any]


class StepFailed(Exception):
    def __init__(self, step: str, message: str) -> None:
        super().__init__(message)
        self.step = step
        self.message = message


@dataclass
class Dependencies:
    graph: Any  # GraphMailClient
    lookup: AsnLookup
    extractor: Extractor
    store: ImportStore


@dataclass
class BatchSummary:
    found: int = 0
    skipped: int = 0
    processed: int = 0
    needs_review: int = 0
    failed: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: Decimal | None = None
    error: str | None = None
    records: list[MailRecord] = field(default_factory=list)

    def as_output(self) -> dict[str, Any]:
        return {
            "found": self.found,
            "skipped": self.skipped,
            "processed": self.processed,
            "needs_review": self.needs_review,
            "failed": self.failed,
        }


def process_message(message: MailMessage, deps: Dependencies, *, mailbox: str) -> MailRecord:
    """Ejecuta los pasos 1 a 5. No guarda (eso lo hace ``run_import``)."""
    state = _State()
    try:
        return _process(message, deps, mailbox=mailbox, state=state)
    except StepFailed as failure:
        return _record(message, mailbox, state, status=MAIL_FAILED, step=failure.step,
                       error=failure.message)


@dataclass
class _State:
    asn_numbers: list[str] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost: Decimal | None = None


def _process(message: MailMessage, deps: Dependencies, *, mailbox: str, state: _State) -> MailRecord:
    # 1. ASN del asunto
    state.asn_numbers = list(message.asn_numbers)
    if not state.asn_numbers:
        raise StepFailed(STEP_ASN_EXTRACTION, "No se encontraron números OI en el asunto")

    # 2. Validación en Mintsoft
    try:
        found = deps.lookup.find(state.asn_numbers)
    except Exception as error:
        raise StepFailed(STEP_ASN_VALIDATION, f"Error al consultar Mintsoft: {_short(error)}")
    missing = [n for n in state.asn_numbers if n not in found]
    if missing:
        raise StepFailed(
            STEP_ASN_VALIDATION, f"ASN no encontrado en Mintsoft: {', '.join(missing)}"
        )

    # 3. Elección de los BL (sin IA)
    if not message.pdf_attachments:
        raise StepFailed(STEP_DOCUMENT_SELECTION, "El correo no trae PDF adjuntos")
    contents: dict[str, bytes] = {}

    def content_of(attachment: MailAttachment) -> bytes:
        if attachment.id not in contents:
            contents[attachment.id] = deps.graph.download_attachment(message.id, attachment.id)
        return contents[attachment.id]

    try:
        selection = select_bills_of_lading(
            message.pdf_attachments,
            name_of=lambda a: a.name,
            text_of=lambda a: read_pdf_text(content_of(a)),
        )
    except Exception as error:
        raise StepFailed(STEP_DOCUMENT_SELECTION, f"No se pudo descargar un PDF: {_short(error)}")
    if selection is None:
        names = ", ".join(a.name for a in message.pdf_attachments)
        raise StepFailed(STEP_DOCUMENT_SELECTION, f"Ningún PDF es un BL ({names})")
    state.documents = [a.name for a in selection.attachments]

    # 4. Lectura de cada BL
    refs: list[DocumentRef] = []
    outcomes: dict[str, Any] = {}
    for attachment in selection.attachments:
        try:
            data = content_of(attachment)
            outcome = deps.extractor(attachment.name, data)
        except Exception as error:
            raise StepFailed(
                STEP_EXTRACTION, f"No se pudo leer {attachment.name}: {_short(error)}"
            )
        state.input_tokens += int(getattr(outcome, "input_tokens", 0) or 0)
        state.output_tokens += int(getattr(outcome, "output_tokens", 0) or 0)
        cost = getattr(outcome, "estimated_cost_usd", None)
        if cost is not None:
            state.cost = (state.cost or Decimal("0")) + Decimal(cost)
        key = str(outcome.source_sha256)
        outcomes[key] = outcome
        if key not in {ref.key for ref in refs}:
            refs.append(DocumentRef(key=key, name=attachment.name, text=read_pdf_text(data)))

    # 5. Asociación ASN ↔ BL
    rows: list[AsnRow] = []
    for assignment in assign_documents(state.asn_numbers, refs, subject=message.subject):
        mintsoft = found[assignment.asn_number]
        if assignment.document is None:
            rows.append(_asn_row(mintsoft, None, None, None, NEEDS_REVIEW, assignment.reason))
            continue
        outcome = outcomes[assignment.document.key]
        status = ACCEPTED if outcome.review_status == ACCEPTED else NEEDS_REVIEW
        issues = list(getattr(outcome, "review_issues", ()) or ())
        reason = None if status == ACCEPTED else (", ".join(issues) or "revisar datos del BL")
        rows.append(
            _asn_row(mintsoft, assignment.document, assignment.rule, outcome, status, reason)
        )

    status = MAIL_PROCESSED if all(r.review_status == ACCEPTED for r in rows) else MAIL_NEEDS_REVIEW
    return _record(message, mailbox, state, status=status, rows=rows)


def _asn_row(mintsoft, document, rule, outcome, status, reason) -> AsnRow:
    return AsnRow(
        asn_number=mintsoft.asn_number,
        mintsoft_asn_ids=tuple(mintsoft.asn_ids),
        client_short_name=mintsoft.client_short_name,
        document_sha256=str(outcome.source_sha256) if outcome is not None else None,
        document_name=document.name if document is not None else None,
        match_rule=rule,
        review_status=status,
        review_reason=reason,
    )


def _record(
    message: MailMessage,
    mailbox: str,
    state: _State,
    *,
    status: str,
    step: str | None = None,
    error: str | None = None,
    rows: list[AsnRow] | None = None,
) -> MailRecord:
    return MailRecord(
        internet_message_id=message.internet_message_id or message.id,
        graph_message_id=message.id,
        mailbox=mailbox,
        subject=message.subject,
        sender=message.sender or None,
        received_at=message.received_at or None,
        asn_numbers=tuple(state.asn_numbers or message.asn_numbers),
        documents=tuple(state.documents),
        status=status,
        failed_step=step,
        error_message=error,
        input_tokens=state.input_tokens,
        output_tokens=state.output_tokens,
        estimated_cost_usd=state.cost,
        asn_rows=tuple(rows or ()),
    )


def run_import(
    deps: Dependencies,
    *,
    days: int = DEFAULT_LOOKBACK_DAYS,
    subject: str = DEFAULT_SUBJECT,
    triggered_by: str = "manual",
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> BatchSummary:
    """Revisa el buzón, procesa los correos nuevos o fallidos y registra la ejecución."""
    started = time.perf_counter()
    summary = BatchSummary()
    mailbox = str(deps.graph.mailbox or "")
    try:
        messages = find_messages_with_pdf(
            deps.graph,
            subject_contains=subject,
            since=now() - timedelta(days=days),
            include_without_pdf=True,
        )
        summary.found = len(messages)
        known = deps.store.known_statuses(
            [m.internet_message_id or m.id for m in messages]
        )
        for message in messages:
            if not should_process(message, known.get(message.internet_message_id or message.id)):
                summary.skipped += 1
                continue
            record = process_message(message, deps, mailbox=mailbox)
            try:
                deps.store.save_mail(record)
            except Exception as error:
                logger.exception("No se pudo guardar el correo %s", record.internet_message_id)
                summary.failed += 1
                summary.error = f"{STEP_SAVE}: {_short(error)}"
                continue
            summary.records.append(record)
            _tally(summary, record)
    except Exception as error:
        logger.exception("La revisión del buzón falló")
        summary.error = _short(error)

    deps.store.insert_batch_run(
        BatchRun(
            status="failed" if summary.error or summary.failed else "processed",
            output=summary.as_output(),
            error_message=summary.error,
            duration_ms=int((time.perf_counter() - started) * 1000),
            input_tokens=summary.input_tokens,
            output_tokens=summary.output_tokens,
            estimated_cost_usd=summary.estimated_cost_usd,
            triggered_by=triggered_by,
        )
    )
    return summary


def is_reply_without_pdf(message: MailMessage) -> bool:
    return not message.pdf_attachments and bool(_REPLY_PREFIX.match(message.subject or ""))


def should_process(message: MailMessage, known: tuple[str, str | None] | None) -> bool:
    """Nuevo, o fallido en un paso que vale la pena reintentar."""
    if is_reply_without_pdf(message):
        return False
    if known is None:
        return True
    status, failed_step = known
    return status == MAIL_FAILED and failed_step in RETRYABLE_STEPS


def _tally(summary: BatchSummary, record: MailRecord) -> None:
    if record.status == MAIL_PROCESSED:
        summary.processed += 1
    elif record.status == MAIL_NEEDS_REVIEW:
        summary.needs_review += 1
    else:
        summary.failed += 1
    summary.input_tokens += record.input_tokens
    summary.output_tokens += record.output_tokens
    if record.estimated_cost_usd is not None:
        summary.estimated_cost_usd = (summary.estimated_cost_usd or Decimal("0")) + Decimal(
            record.estimated_cost_usd
        )


def container_size_extractor(client: Any, store: Any, *, triggered_by: str) -> Extractor:
    """Extractor real: guarda el PDF en un temporal y usa ``run_container_size``."""
    from services.automations.container_size.run import run_container_size

    def extract(name: str, data: bytes) -> Any:
        safe = re.sub(r"[^A-Za-z0-9._ -]+", "_", name).strip() or "documento.pdf"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / safe
            path.write_bytes(data)
            return run_container_size(path, client=client, store=store, triggered_by=triggered_by)

    return extract


def _short(error: BaseException) -> str:
    text = str(error).strip()
    first = text.splitlines()[0].strip() if text else type(error).__name__
    return first[:300]
