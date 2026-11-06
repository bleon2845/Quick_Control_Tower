from datetime import datetime, timezone

from services.automations.mail.inbox import (
    find_messages_with_pdf,
    normalize_text,
    subject_matches,
)


class FakeGraph:
    """Simula GraphMailClient.iter_items con respuestas por ruta."""

    mailbox = "docs@example.com"

    def __init__(self, messages, attachments):
        self.messages = messages
        self.attachments = attachments
        self.calls = []

    def iter_items(self, path, params=None, *, max_items=None):
        self.calls.append((path, params))
        if path.endswith("/attachments"):
            message_id = path.split("/messages/")[1].split("/")[0]
            return iter(self.attachments.get(message_id, []))
        return iter(self.messages)


def _message(message_id, subject):
    return {
        "id": message_id,
        "subject": subject,
        "from": {"emailAddress": {"address": "agent@example.com"}},
        "receivedDateTime": "2026-10-20T10:00:00Z",
        "internetMessageId": f"<{message_id}@example.com>",
    }


def _pdf(name, content_type="application/pdf", inline=False):
    return {"id": f"a-{name}", "name": name, "contentType": content_type, "size": 2048, "isInline": inline}


SINCE = datetime(2026, 10, 1, tzinfo=timezone.utc)


def test_subject_match_ignores_accents_and_case():
    assert subject_matches("RE: Documentos Importacion - MAEU123", "DOCUMENTOS IMPORTACIÓN")
    assert subject_matches("DOCUMENTOS  IMPORTACIÓN", "documentos importacion")
    assert not subject_matches("Documentos exportación", "DOCUMENTOS IMPORTACIÓN")
    assert normalize_text(" Ação  ") == "acao"


def test_finds_only_matching_subjects_with_hbl_pdf():
    graph = FakeGraph(
        messages=[
            _message("m1", "DOCUMENTOS IMPORTACIÓN MAEU1"),
            _message("m2", "Factura octubre"),
            _message("m3", "Documentos importacion MAEU2"),
            _message("m4", "DOCUMENTOS IMPORTACIÓN sin HBL"),
        ],
        attachments={
            "m1": [_pdf("MAEU1_HBL.pdf"), _pdf("MAEU1_Invoice.pdf"), _pdf("logo.png", "image/png")],
            "m3": [_pdf("maeu2_hbl.PDF", content_type="application/octet-stream")],
            "m4": [_pdf("Packing.pdf")],
        },
    )
    found = find_messages_with_pdf(
        graph, subject_contains="DOCUMENTOS IMPORTACIÓN", since=SINCE, attachment_name_contains="HBL"
    )
    assert [m.id for m in found] == ["m1", "m3"]
    assert [a.name for a in found[0].pdf_attachments] == ["MAEU1_HBL.pdf"]
    assert found[0].sender == "agent@example.com"
    # El correo que no coincide en asunto no consulta adjuntos.
    assert not any("/messages/m2/" in path for path, _ in graph.calls)


def test_inline_pdfs_are_ignored():
    graph = FakeGraph(
        messages=[_message("m1", "DOCUMENTOS IMPORTACIÓN")],
        attachments={"m1": [_pdf("HBL.pdf", inline=True)]},
    )
    assert find_messages_with_pdf(graph, subject_contains="DOCUMENTOS IMPORTACIÓN", since=SINCE) == []


def test_query_filters_date_and_attachments():
    graph = FakeGraph(messages=[], attachments={})
    find_messages_with_pdf(graph, subject_contains="X", since=SINCE)
    path, params = graph.calls[0]
    assert path == "users/docs%40example.com/mailFolders/inbox/messages"
    assert params["$filter"] == "receivedDateTime ge 2026-10-01T00:00:00Z and hasAttachments eq true"
    assert params["$orderby"] == "receivedDateTime desc"
