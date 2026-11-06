"""Persistencia de correos procesados y resultados por ASN (scripts/101)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import bindparam, text

AUTOMATION_NAME = "import_documents"

MAIL_PROCESSED = "processed"
MAIL_NEEDS_REVIEW = "needs_review"
MAIL_FAILED = "failed"


@dataclass(frozen=True)
class AsnRow:
    asn_number: str
    mintsoft_asn_ids: tuple[int, ...]
    client_short_name: str | None
    document_sha256: str | None
    document_name: str | None
    match_rule: str | None
    review_status: str
    review_reason: str | None


@dataclass(frozen=True)
class MailRecord:
    internet_message_id: str
    graph_message_id: str
    mailbox: str
    subject: str
    sender: str | None
    received_at: str | None
    asn_numbers: tuple[str, ...]
    documents: tuple[str, ...]
    status: str
    failed_step: str | None
    error_message: str | None
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: Decimal | None = None
    asn_rows: tuple[AsnRow, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class BatchRun:
    status: str
    output: dict[str, Any]
    error_message: str | None
    duration_ms: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: Decimal | None
    triggered_by: str


class ImportStore(Protocol):
    def known_statuses(self, message_ids: Sequence[str]) -> dict[str, tuple[str, str | None]]:
        """internet_message_id → (estado, paso fallido)."""
        ...

    def save_mail(self, record: MailRecord) -> None: ...

    def insert_batch_run(self, run: BatchRun) -> None: ...


class MemoryImportStore:
    """Para pruebas y para ``--dry-run`` (no escribe en la base de datos)."""

    def __init__(self) -> None:
        self.mails: dict[str, MailRecord] = {}
        self.attempts: dict[str, int] = {}
        self.asns: dict[str, AsnRow] = {}
        self.runs: list[BatchRun] = []

    def known_statuses(self, message_ids: Sequence[str]) -> dict[str, tuple[str, str | None]]:
        return {
            mid: (self.mails[mid].status, self.mails[mid].failed_step)
            for mid in message_ids
            if mid in self.mails
        }

    def save_mail(self, record: MailRecord) -> None:
        self.mails[record.internet_message_id] = record
        self.attempts[record.internet_message_id] = (
            self.attempts.get(record.internet_message_id, 0) + 1
        )
        for row in record.asn_rows:
            current = self.asns.get(row.asn_number)
            if current is None or current.review_status != "accepted":
                self.asns[row.asn_number] = row

    def insert_batch_run(self, run: BatchRun) -> None:
        self.runs.append(run)


_KNOWN_SQL = text(
    """
    SELECT internet_message_id, status, failed_step
    FROM automation_import_mail
    WHERE internet_message_id IN :ids
    """
).bindparams(bindparam("ids", expanding=True))

_UPSERT_MAIL_SQL = text(
    """
    INSERT INTO automation_import_mail (
        internet_message_id, graph_message_id, mailbox, subject, sender, received_at,
        asn_numbers, documents, status, failed_step, error_message,
        input_tokens, output_tokens, estimated_cost_usd
    )
    VALUES (
        :internet_message_id, :graph_message_id, :mailbox, :subject, :sender,
        CAST(:received_at AS timestamptz),
        :asn_numbers, :documents, :status, :failed_step, :error_message,
        :input_tokens, :output_tokens, :estimated_cost_usd
    )
    ON CONFLICT (internet_message_id) DO UPDATE SET
        graph_message_id = EXCLUDED.graph_message_id,
        subject = EXCLUDED.subject,
        asn_numbers = EXCLUDED.asn_numbers,
        documents = EXCLUDED.documents,
        status = EXCLUDED.status,
        failed_step = EXCLUDED.failed_step,
        error_message = EXCLUDED.error_message,
        attempts = automation_import_mail.attempts + 1,
        input_tokens = automation_import_mail.input_tokens + EXCLUDED.input_tokens,
        output_tokens = automation_import_mail.output_tokens + EXCLUDED.output_tokens,
        estimated_cost_usd = CASE
            WHEN EXCLUDED.estimated_cost_usd IS NULL THEN automation_import_mail.estimated_cost_usd
            ELSE COALESCE(automation_import_mail.estimated_cost_usd, 0) + EXCLUDED.estimated_cost_usd
        END,
        last_attempt_at = now()
    RETURNING id
    """
)

# Un ASN aceptado no se reemplaza; uno en revisión sí (por ejemplo, llegó un BL definitivo).
_UPSERT_ASN_SQL = text(
    """
    INSERT INTO automation_import_asn (
        asn_number, mintsoft_asn_ids, client_short_name, mail_id, document_sha256,
        document_name, match_rule, review_status, review_reason
    )
    VALUES (
        :asn_number, :mintsoft_asn_ids, :client_short_name, :mail_id, :document_sha256,
        :document_name, :match_rule, :review_status, :review_reason
    )
    ON CONFLICT (asn_number) DO UPDATE SET
        mintsoft_asn_ids = EXCLUDED.mintsoft_asn_ids,
        client_short_name = EXCLUDED.client_short_name,
        mail_id = EXCLUDED.mail_id,
        document_sha256 = EXCLUDED.document_sha256,
        document_name = EXCLUDED.document_name,
        match_rule = EXCLUDED.match_rule,
        review_status = EXCLUDED.review_status,
        review_reason = EXCLUDED.review_reason,
        updated_at = now()
    WHERE automation_import_asn.review_status <> 'accepted'
    """
)

_INSERT_RUN_SQL = text(
    """
    INSERT INTO automation_run (
        automation, finished_at, status, input_ref, output_json, error_message,
        duration_ms, input_tokens, output_tokens, estimated_cost_usd, triggered_by
    )
    VALUES (
        :automation, now(), :status, :input_ref, CAST(:output_json AS jsonb), :error_message,
        :duration_ms, :input_tokens, :output_tokens, :estimated_cost_usd, :triggered_by
    )
    """
)


class PostgresImportStore:
    def __init__(self, begin: Any = None) -> None:
        if begin is None:
            from services.database import engine

            begin = engine.begin
        self._begin = begin

    def known_statuses(self, message_ids: Sequence[str]) -> dict[str, tuple[str, str | None]]:
        ids = [m for m in message_ids if m]
        if not ids:
            return {}
        with self._begin() as conn:
            rows = conn.execute(_KNOWN_SQL, {"ids": ids}).mappings().all()
        return {
            str(r["internet_message_id"]): (str(r["status"]), r["failed_step"]) for r in rows
        }

    def save_mail(self, record: MailRecord) -> None:
        """Correo y filas de ASN en una sola transacción."""
        with self._begin() as conn:
            mail_id = conn.execute(_UPSERT_MAIL_SQL, _mail_params(record)).scalar_one()
            for row in record.asn_rows:
                conn.execute(_UPSERT_ASN_SQL, _asn_params(row, int(mail_id)))

    def insert_batch_run(self, run: BatchRun) -> None:
        with self._begin() as conn:
            conn.execute(
                _INSERT_RUN_SQL,
                {
                    "automation": AUTOMATION_NAME,
                    "status": run.status,
                    "input_ref": "outlook",
                    "output_json": json.dumps(run.output),
                    "error_message": run.error_message,
                    "duration_ms": run.duration_ms,
                    "input_tokens": run.input_tokens,
                    "output_tokens": run.output_tokens,
                    "estimated_cost_usd": run.estimated_cost_usd,
                    "triggered_by": run.triggered_by,
                },
            )


def _mail_params(record: MailRecord) -> dict[str, Any]:
    return {
        "internet_message_id": record.internet_message_id,
        "graph_message_id": record.graph_message_id,
        "mailbox": record.mailbox,
        "subject": record.subject,
        "sender": record.sender,
        "received_at": record.received_at or None,
        "asn_numbers": list(record.asn_numbers),
        "documents": list(record.documents),
        "status": record.status,
        "failed_step": record.failed_step,
        "error_message": record.error_message,
        "input_tokens": record.input_tokens,
        "output_tokens": record.output_tokens,
        "estimated_cost_usd": record.estimated_cost_usd,
    }


def _asn_params(row: AsnRow, mail_id: int) -> dict[str, Any]:
    return {
        "asn_number": row.asn_number,
        "mintsoft_asn_ids": list(row.mintsoft_asn_ids),
        "client_short_name": row.client_short_name,
        "mail_id": mail_id,
        "document_sha256": row.document_sha256,
        "document_name": row.document_name,
        "match_rule": row.match_rule,
        "review_status": row.review_status,
        "review_reason": row.review_reason,
    }
