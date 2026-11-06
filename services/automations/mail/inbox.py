"""Búsqueda de correos y adjuntos PDF en un buzón (solo lectura)."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import quote

from services.automations.mail.asn import extract_asn_numbers
from services.automations.mail.graph_client import GraphMailClient

_MESSAGE_FIELDS = "id,subject,from,receivedDateTime,hasAttachments,internetMessageId"
_ATTACHMENT_FIELDS = "id,name,contentType,size,isInline"
_PAGE_SIZE = 50


@dataclass(frozen=True)
class MailAttachment:
    id: str
    name: str
    content_type: str
    size: int


@dataclass(frozen=True)
class MailMessage:
    id: str
    internet_message_id: str
    subject: str
    sender: str
    received_at: str
    pdf_attachments: list[MailAttachment] = field(default_factory=list)
    asn_numbers: list[str] = field(default_factory=list)


def normalize_text(value: str) -> str:
    """Mayúsculas/minúsculas, tildes y espacios no importan al comparar."""
    decomposed = unicodedata.normalize("NFKD", value or "")
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(without_accents.casefold().split())


def subject_matches(subject: str, expected: str) -> bool:
    return normalize_text(expected) in normalize_text(subject)


def is_pdf(attachment: dict) -> bool:
    name = str(attachment.get("name") or "").lower()
    content_type = str(attachment.get("contentType") or "").lower()
    return content_type == "application/pdf" or name.endswith(".pdf")


def find_messages_with_pdf(
    client: GraphMailClient,
    *,
    subject_contains: str,
    since: datetime,
    attachment_name_contains: str | None = None,
    mailbox: str | None = None,
    folder: str = "inbox",
    max_messages: int = 500,
    include_without_pdf: bool = False,
) -> list[MailMessage]:
    """Correos del ``folder`` desde ``since`` cuyo asunto contiene el texto y traen PDF.

    Graph no filtra bien por fragmento de asunto, así que trae los correos con adjuntos
    del periodo y compara el asunto aquí (sin importar tildes ni mayúsculas).
    Si se indica ``attachment_name_contains``, solo cuentan los PDF con ese texto en el nombre.
    Con ``include_without_pdf`` también devuelve los correos del asunto sin PDF (lista vacía),
    para registrarlos como fallidos.
    """
    target = mailbox or client.mailbox
    if not target:
        raise ValueError("Falta el buzón (MS_GRAPH_MAILBOX)")
    since_utc = since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = f"users/{quote(target)}/mailFolders/{quote(folder)}"
    params = {
        "$select": _MESSAGE_FIELDS,
        "$filter": (
            f"receivedDateTime ge {since_utc}"
            if include_without_pdf
            else f"receivedDateTime ge {since_utc} and hasAttachments eq true"
        ),
        "$orderby": "receivedDateTime desc",
        "$top": str(_PAGE_SIZE),
    }
    results: list[MailMessage] = []
    for item in client.iter_items(f"{base}/messages", params, max_items=max_messages):
        subject = str(item.get("subject") or "")
        if not subject_matches(subject, subject_contains):
            continue
        pdfs = (
            list_pdf_attachments(
                client, item["id"], mailbox=target, name_contains=attachment_name_contains
            )
            if item.get("hasAttachments", True)
            else []
        )
        if not pdfs and not include_without_pdf:
            continue
        sender = ((item.get("from") or {}).get("emailAddress") or {}).get("address", "")
        results.append(
            MailMessage(
                id=str(item["id"]),
                internet_message_id=str(item.get("internetMessageId") or ""),
                subject=subject,
                sender=str(sender),
                received_at=str(item.get("receivedDateTime") or ""),
                pdf_attachments=pdfs,
                asn_numbers=extract_asn_numbers(subject),
            )
        )
    return results


def list_pdf_attachments(
    client: GraphMailClient,
    message_id: str,
    *,
    mailbox: str | None = None,
    name_contains: str | None = None,
) -> list[MailAttachment]:
    """Adjuntos PDF del correo (sin descargar el contenido)."""
    target = mailbox or client.mailbox
    path = f"users/{quote(str(target))}/messages/{quote(message_id, safe='')}/attachments"
    needle = normalize_text(name_contains) if name_contains else None
    attachments: list[MailAttachment] = []
    for item in client.iter_items(path, {"$select": _ATTACHMENT_FIELDS}):
        if item.get("isInline") or not is_pdf(item):
            continue
        name = str(item.get("name") or "")
        if needle and needle not in normalize_text(name):
            continue
        attachments.append(
            MailAttachment(
                id=str(item["id"]),
                name=name,
                content_type=str(item.get("contentType") or ""),
                size=int(item.get("size") or 0),
            )
        )
    return attachments
