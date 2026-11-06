"""Automatización de documentos de importación. Sin red, sin Claude y sin base de datos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from services.automations.import_documents import pipeline as pipeline_module
from services.automations.import_documents.matching import (
    RULE_CLIENT,
    RULE_NAME,
    RULE_SINGLE,
    RULE_TEXT,
    DocumentRef,
    assign_documents,
    subject_labels,
)
from services.automations.import_documents.mintsoft import (
    MintsoftAsn,
    PostgresAsnLookup,
    group_rows,
)
from services.automations.import_documents.pipeline import (
    STEP_ASN_EXTRACTION,
    STEP_ASN_VALIDATION,
    STEP_DOCUMENT_SELECTION,
    STEP_EXTRACTION,
    Dependencies,
    process_message,
    run_import,
)
from services.automations.import_documents.store import MemoryImportStore
from services.automations.mail.asn import extract_asn_numbers
from services.automations.mail.inbox import MailAttachment, MailMessage

SUBJECT_TWO = "Fw: DOCUMENTOS IMPORTACIÓN // OI 26000049 LANDERS - OI 26000050 INCAMETAL // 1X40HC"
SUBJECT_KITCHEN = "Fw: DOCUMENTOS IMPORTACIÓN // OI 26000038-26000041 // KITCHEN - LANDERS USA"


# --- asociación ASN ↔ BL -------------------------------------------------------------


def test_subject_labels():
    assert subject_labels(SUBJECT_TWO) == {"26000049": "LANDERS", "26000050": "INCAMETAL"}
    assert subject_labels(SUBJECT_KITCHEN) == {}


def _doc(key, name, text=""):
    return DocumentRef(key=key, name=name, text=text)


def test_single_bl_applies_to_every_asn():
    result = assign_documents(["26000038", "26000041"], [_doc("a", "HBL.pdf")], subject="")
    assert [(r.asn_number, r.document.key, r.rule) for r in result] == [
        ("26000038", "a", RULE_SINGLE),
        ("26000041", "a", RULE_SINGLE),
    ]


def test_match_by_number_in_name():
    docs = [_doc("l", "BL LANDERS - OI 26000059.PDF"), _doc("i", "BL INCAMETAL - OI 26000060.PDF")]
    result = assign_documents(["26000059", "26000060"], docs, subject="")
    assert [(r.document.key, r.rule) for r in result] == [("l", RULE_NAME), ("i", RULE_NAME)]


def test_match_by_number_in_pdf_text():
    docs = [_doc("a", "MULTBL 1.PDF", "MARKS OI-26000049"), _doc("b", "MULTBL 2.PDF", "OI 26000050")]
    result = assign_documents(["26000049", "26000050"], docs, subject="")
    assert [(r.document.key, r.rule) for r in result] == [("a", RULE_TEXT), ("b", RULE_TEXT)]


def test_match_by_client_label():
    docs = [_doc("i", "MULTBL INCAMETAL.PDF"), _doc("l", "MULTBL LANDERS.PDF")]
    result = assign_documents(["26000049", "26000050"], docs, subject=SUBJECT_TWO)
    assert [(r.document.key, r.rule) for r in result] == [("l", RULE_CLIENT), ("i", RULE_CLIENT)]


def test_unmatched_asn_goes_to_review():
    docs = [_doc("a", "MULTBL 1.PDF"), _doc("b", "MULTBL 2.PDF")]
    result = assign_documents(["26000049"], docs, subject="OI 26000049")
    assert result[0].document is None
    assert result[0].reason == "no se pudo asociar a un BL"


# --- Mintsoft ----------------------------------------------------------------------


def test_group_rows_collects_every_asn_id():
    rows = [
        {"asn_number": "26000059", "asn_id": 2250, "client_short_name": "LANDERS"},
        {"asn_number": "26000059", "asn_id": 2264, "client_short_name": "LANDERS"},
    ]
    assert group_rows(rows)["26000059"] == MintsoftAsn("26000059", (2250, 2264), "LANDERS")


def test_postgres_lookup_matches_po_reference_prefix():
    calls = []

    class _Conn:
        def execute(self, statement, params):
            calls.append((str(statement), params))

            class _Result:
                def mappings(self):
                    return self

                def all(self):
                    return [{"asn_number": "26000038", "asn_id": 2444, "client_short_name": "LANDERS"}]

            return _Result()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    found = PostgresAsnLookup(connect=_Conn).find(["26000038"])
    assert found["26000038"].asn_ids == (2444,)
    assert "split_part(po_reference, '-', 1)" in calls[0][0]
    assert calls[0][1] == {"numbers": ["26000038"]}
    assert PostgresAsnLookup(connect=_Conn).find([]) == {}


# --- proceso por correo ---------------------------------------------------------------


class FakeLookup:
    def __init__(self, known):
        self.known = known

    def find(self, numbers):
        return {
            n: MintsoftAsn(n, (int(n[-4:]),), "LANDERS") for n in numbers if n in self.known
        }


class FakeGraph:
    mailbox = "docs@example.com"

    def __init__(self, files, messages=()):
        self.files = files
        self.messages = list(messages)
        self.downloads = []

    def download_attachment(self, message_id, attachment_id):
        self.downloads.append(attachment_id)
        return self.files[attachment_id]


@dataclass
class FakeOutcome:
    source_sha256: str
    review_status: str = "accepted"
    review_issues: tuple = ()
    input_tokens: int = 100
    output_tokens: int = 10
    estimated_cost_usd: Decimal | None = Decimal("0.01")


def _extractor(statuses=None, calls=None):
    def extract(name, data):
        if calls is not None:
            calls.append(name)
        status = (statuses or {}).get(name, "accepted")
        issues = ("sin puerto de origen",) if status != "accepted" else ()
        return FakeOutcome(source_sha256=f"sha-{name}", review_status=status, review_issues=issues)

    return extract


def _message(subject, names, message_id="m1"):
    attachments = [MailAttachment(id=n, name=n, content_type="application/pdf", size=1) for n in names]
    return MailMessage(
        id=message_id,
        internet_message_id=f"<{message_id}@x>",
        subject=subject,
        sender="ops@example.com",
        received_at="2026-10-20T10:00:00Z",
        pdf_attachments=attachments,
        asn_numbers=extract_asn_numbers(subject),
    )


def _deps(known, files, *, statuses=None, calls=None, store=None):
    return Dependencies(
        graph=FakeGraph(files),
        lookup=FakeLookup(known),
        extractor=_extractor(statuses, calls),
        store=store or MemoryImportStore(),
    )


@pytest.fixture(autouse=True)
def _no_pdf_parsing(monkeypatch):
    # El "PDF" de prueba es texto plano.
    monkeypatch.setattr(pipeline_module, "read_pdf_text", lambda data: data.decode())


def test_full_success_with_two_bls():
    names = ["IEX102.pdf", "MULTBL LANDERS.PDF", "MULTBL INCAMETAL.PDF"]
    files = {n: b"BILL OF LADING" if "MULTBL" in n else b"INVOICE" for n in names}
    deps = _deps({"26000049", "26000050"}, files)
    record = process_message(_message(SUBJECT_TWO, names), deps, mailbox="docs@example.com")

    assert record.status == "processed"
    assert record.failed_step is None
    assert record.documents == ("MULTBL LANDERS.PDF", "MULTBL INCAMETAL.PDF")
    rows = {r.asn_number: r for r in record.asn_rows}
    assert rows["26000049"].document_name == "MULTBL LANDERS.PDF"
    assert rows["26000050"].document_name == "MULTBL INCAMETAL.PDF"
    assert rows["26000049"].mintsoft_asn_ids == (49,)
    assert record.input_tokens == 200
    assert record.estimated_cost_usd == Decimal("0.02")
    # Elegidos por nombre: no se descargaron facturas.
    assert "IEX102.pdf" not in deps.graph.downloads


def test_missing_asn_in_subject_fails_first_step():
    deps = _deps(set(), {})
    record = process_message(_message("DOCUMENTOS IMPORTACIÓN", ["HBL.pdf"]), deps, mailbox="x")
    assert record.status == "failed"
    assert record.failed_step == STEP_ASN_EXTRACTION


def test_asn_not_in_mintsoft_stops_before_claude():
    calls = []
    deps = _deps({"26000049"}, {"HBL.pdf": b"BILL OF LADING"}, calls=calls)
    record = process_message(_message(SUBJECT_TWO, ["HBL.pdf"]), deps, mailbox="x")
    assert record.status == "failed"
    assert record.failed_step == STEP_ASN_VALIDATION
    assert record.error_message == "ASN no encontrado en Mintsoft: 26000050"
    assert calls == []  # no gasta tokens
    assert record.asn_rows == ()


def test_mintsoft_error_is_a_validation_failure():
    class Broken:
        def find(self, numbers):
            raise RuntimeError("timeout")

    deps = _deps(set(), {})
    deps.lookup = Broken()
    record = process_message(_message(SUBJECT_TWO, ["HBL.pdf"]), deps, mailbox="x")
    assert record.failed_step == STEP_ASN_VALIDATION
    assert "timeout" in record.error_message


def test_no_bl_among_pdfs():
    files = {"BK 9065724.PDF": b"BOOKING CONFIRMATION"}
    deps = _deps({"26000049", "26000050"}, files)
    record = process_message(_message(SUBJECT_TWO, list(files)), deps, mailbox="x")
    assert record.failed_step == STEP_DOCUMENT_SELECTION
    assert "BK 9065724.PDF" in record.error_message


def test_mail_without_pdf():
    deps = _deps({"26000049", "26000050"}, {})
    record = process_message(_message(SUBJECT_TWO, []), deps, mailbox="x")
    assert record.failed_step == STEP_DOCUMENT_SELECTION


def test_extraction_error_is_reported():
    deps = _deps({"26000038", "26000041"}, {"X_HBL.pdf": b"BILL OF LADING"})

    def boom(name, data):
        raise RuntimeError("Claude no respondió")

    deps.extractor = boom
    record = process_message(_message(SUBJECT_KITCHEN, ["X_HBL.pdf"]), deps, mailbox="x")
    assert record.failed_step == STEP_EXTRACTION
    assert "Claude no respondió" in record.error_message


def test_bl_needing_review_marks_mail_for_review():
    deps = _deps(
        {"26000038", "26000041"},
        {"X_HBL.pdf": b"BILL OF LADING"},
        statuses={"X_HBL.pdf": "needs_review"},
    )
    record = process_message(_message(SUBJECT_KITCHEN, ["X_HBL.pdf"]), deps, mailbox="x")
    assert record.status == "needs_review"
    assert {r.review_reason for r in record.asn_rows} == {"sin puerto de origen"}


# --- ejecución por lote ---------------------------------------------------------------


def _run(deps, messages, monkeypatch):
    monkeypatch.setattr(
        pipeline_module, "find_messages_with_pdf", lambda *a, **k: list(messages)
    )
    return run_import(deps, now=lambda: datetime(2026, 10, 28, tzinfo=timezone.utc))


def test_run_skips_done_mails_and_retries_failed(monkeypatch):
    files = {"X_HBL.pdf": b"BILL OF LADING"}
    store = MemoryImportStore()
    deps = _deps({"26000038"}, files, store=store)  # 26000041 aún no está en Mintsoft
    message = _message(SUBJECT_KITCHEN, ["X_HBL.pdf"])

    first = _run(deps, [message], monkeypatch)
    assert (first.failed, first.processed) == (1, 0)
    assert store.runs[-1].status == "failed"

    deps.lookup = FakeLookup({"26000038", "26000041"})  # ya se sincronizó
    second = _run(deps, [message], monkeypatch)
    assert (second.failed, second.processed) == (0, 1)
    assert store.attempts["<m1@x>"] == 2
    assert set(store.asns) == {"26000038", "26000041"}

    third = _run(deps, [message], monkeypatch)
    assert third.skipped == 1
    assert store.attempts["<m1@x>"] == 2
    assert store.runs[-1].status == "processed"


def test_run_records_mailbox_errors(monkeypatch):
    store = MemoryImportStore()
    deps = _deps(set(), {}, store=store)

    def broken(*args, **kwargs):
        raise ConnectionError("Graph caído")

    monkeypatch.setattr(pipeline_module, "find_messages_with_pdf", broken)
    summary = run_import(deps)
    assert summary.error == "Graph caído"
    assert store.runs[0].status == "failed"
    assert store.runs[0].error_message == "Graph caído"


def test_accepted_asn_is_not_replaced():
    store = MemoryImportStore()
    deps = _deps({"26000038", "26000041"}, {"X_HBL.pdf": b"BILL OF LADING"}, store=store)
    good = process_message(_message(SUBJECT_KITCHEN, ["X_HBL.pdf"]), deps, mailbox="x")
    store.save_mail(good)
    deps.extractor = _extractor({"X_HBL.pdf": "needs_review"})
    later = process_message(
        _message(SUBJECT_KITCHEN, ["X_HBL.pdf"], message_id="m2"), deps, mailbox="x"
    )
    store.save_mail(later)
    assert store.asns["26000038"].review_status == "accepted"


def test_replies_without_pdf_are_ignored(monkeypatch):
    store = MemoryImportStore()
    deps = _deps(set(), {}, store=store)
    reply = _message("RE: " + SUBJECT_KITCHEN, [])
    summary = _run(deps, [reply], monkeypatch)
    assert (summary.skipped, summary.failed) == (1, 0)
    assert store.mails == {}


def test_permanent_failures_are_not_retried(monkeypatch):
    store = MemoryImportStore()
    files = {"BK 9065724.PDF": b"BOOKING"}
    deps = _deps({"26000049", "26000050"}, files, store=store)
    message = _message(SUBJECT_TWO, list(files))
    first = _run(deps, [message], monkeypatch)
    assert first.failed == 1
    second = _run(deps, [message], monkeypatch)
    assert second.skipped == 1
    assert store.attempts["<m1@x>"] == 1


# --- consultas del panel ---------------------------------------------------------------


class _FakeConn:
    """Devuelve filas según un texto que aparece en la consulta."""

    def __init__(self, answers):
        self.answers = answers
        self.queries = []

    def execute(self, statement, params):
        sql = str(statement)
        self.queries.append((sql, params))
        rows = next((rows for key, rows in self.answers.items() if key in sql), [])

        class _Result:
            def mappings(self):
                return self

            def __iter__(self):
                return iter(rows)

            def first(self):
                return rows[0] if rows else None

        return _Result()


def test_fetch_summary_counts_and_success_rate():
    from services.automations.import_documents.queries import fetch_summary

    conn = _FakeConn(
        {
            "GROUP BY status": [
                {"status": "processed", "total": 9, "input_tokens": 1000, "output_tokens": 50, "cost": Decimal("0.30")},
                {"status": "failed", "total": 1, "input_tokens": 0, "output_tokens": 0, "cost": None},
            ],
            "GROUP BY failed_step": [{"failed_step": "document_selection", "total": 1}],
            "GROUP BY a.review_status": [{"review_status": "accepted", "total": 18}],
            "FROM automation_run": [
                {
                    "started_at": datetime(2026, 10, 28, 10, tzinfo=timezone.utc),
                    "finished_at": None,
                    "status": "failed",
                    "output_json": {"found": 10, "processed": 9, "failed": 1},
                    "error_message": None,
                    "duration_ms": 1200,
                    "triggered_by": "scheduler",
                }
            ],
        }
    )
    summary = fetch_summary(conn, days=30)
    assert summary["mails"] == {"processed": 9, "needs_review": 0, "failed": 1, "total": 10}
    assert summary["successRate"] == 0.9
    assert summary["failedSteps"] == {"document_selection": 1}
    assert summary["asns"] == {"accepted": 18, "needs_review": 0, "total": 18}
    assert summary["estimatedCostUsd"] == pytest.approx(0.30)
    assert summary["lastRun"]["processed"] == 9


def test_fetch_summary_prices_tokens_when_stored_cost_is_empty():
    from unittest.mock import patch

    from services.automations.import_documents.queries import fetch_summary

    conn = _FakeConn(
        {
            "GROUP BY status": [
                {
                    "status": "processed",
                    "total": 2,
                    "input_tokens": 1_000_000,
                    "output_tokens": 0,
                    "cost": None,
                }
            ],
            "GROUP BY failed_step": [],
            "GROUP BY a.review_status": [],
            "FROM automation_run": [],
        }
    )
    with patch(
        "services.automations.claude_client.get_config_value",
        side_effect=lambda key, **_: {"ANTHROPIC_INPUT_USD_PER_MILLION": "3", "ANTHROPIC_OUTPUT_USD_PER_MILLION": "15"}.get(key),
    ):
        summary = fetch_summary(conn, days=30)
    assert summary["estimatedCostUsd"] == pytest.approx(3.0)


def test_resolve_mail_cost_uses_rates_when_stored_cost_is_empty():
    from decimal import Decimal
    from unittest.mock import patch

    from services.automations.import_documents.queries import resolve_mail_cost

    assert resolve_mail_cost(10, 2, Decimal("1.25")) == Decimal("1.25")
    assert resolve_mail_cost(0, 0, None) == Decimal("0.000000")
    with patch(
        "services.automations.claude_client.get_config_value",
        side_effect=lambda key, **_: {"ANTHROPIC_INPUT_USD_PER_MILLION": "3", "ANTHROPIC_OUTPUT_USD_PER_MILLION": "15"}.get(key),
    ):
        assert resolve_mail_cost(1_000_000, 1_000_000, None) == Decimal("18.000000")
    with patch("services.automations.claude_client.get_config_value", return_value=None):
        assert resolve_mail_cost(10, 2, None) is None


def test_fetch_claude_billing_log_prices_missing_cost():
    from datetime import datetime, timezone
    from decimal import Decimal
    from unittest.mock import patch

    from services.automations.import_documents.queries import fetch_claude_billing_log

    class _Conn:
        def execute(self, statement):
            assert "claude billing log" in str(statement)

            class _Result:
                def mappings(self):
                    return [
                        {
                            "id": 2,
                            "subject": "OI 26000022",
                            "received_at": datetime(2026, 10, 20, tzinfo=timezone.utc),
                            "asn_numbers": ["26000022", "26000023"],
                            "status": "processed",
                            "input_tokens": 1_000_000,
                            "output_tokens": 0,
                            "estimated_cost_usd": None,
                        },
                        {
                            "id": 1,
                            "subject": "sin pdf",
                            "received_at": datetime(2026, 10, 6, tzinfo=timezone.utc),
                            "asn_numbers": ["26000031"],
                            "status": "failed",
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "estimated_cost_usd": None,
                        },
                    ]

            return _Result()

    with patch(
        "services.automations.claude_client.get_config_value",
        side_effect=lambda key, **_: {"ANTHROPIC_INPUT_USD_PER_MILLION": "3", "ANTHROPIC_OUTPUT_USD_PER_MILLION": "15"}.get(key),
    ):
        log = fetch_claude_billing_log(_Conn())
    assert log["mailCount"] == 2
    assert log["inputTokens"] == 1_000_000
    assert log["estimatedCostUsd"] == pytest.approx(3.0)
    assert log["mails"][0]["asnNumbers"] == ["26000022", "26000023"]
    assert log["mails"][1]["estimatedCostUsd"] == 0.0


def test_fetch_inbound_asn_billing_keeps_one_row_per_asn():
    from datetime import datetime, timezone

    from services.automations.import_documents.queries import fetch_inbound_asn_billing

    class _Conn:
        def execute(self, statement):
            assert "inbound asn billing" in str(statement)

            class _Result:
                def mappings(self):
                    return [
                        {
                            "id": 1743,
                            "client": "LANDERS",
                            "status": "BOOKEDIN",
                            "warehouse": None,
                            "supplier": "  ",
                            "po_reference": "26000045-OI-00011",
                            "estimated_delivery": datetime(2026, 12, 2, tzinfo=timezone.utc),
                            "comments": "",
                            "goods_in_type": "Pallet",
                            "lines": 4,
                            "goods_qty": Decimal("57"),
                            "qty_units": Decimal("40"),
                            "date_booked": datetime(2026, 7, 18, tzinfo=timezone.utc),
                            "asn_number": "26000045",
                            "document_name": "MAEU275448374_HBL.pdf",
                            "package_count": 720,
                            "package_type": "CASES",
                            "container_size": "40",
                        }
                    ]

            return _Result()

    payload = fetch_inbound_asn_billing(_Conn())
    row = payload["asns"][0]
    assert row["id"] == 1743
    assert row["poReference"] == "26000045-OI-00011"
    assert row["supplier"] is None
    assert row["warehouse"] is None
    assert row["lines"] == 4
    assert row["goodsQty"] == 57
    assert row["qtyUnits"] == 40
    assert row["packageCount"] == 720
    assert row["packageType"] == "CASES"
    assert row["containerSize"] == "40"
    assert row["billOfLading"] == "MAEU275448374"
    assert row["status"] == "Invoiced"


def test_inbound_join_fields_stay_on_the_first_row_of_an_asn():
    from services.automations.import_documents.queries import fetch_inbound_asn_billing

    shared = {
        "client": "LANDERS",
        "status": "BOOKEDIN",
        "warehouse": None,
        "supplier": None,
        "estimated_delivery": None,
        "comments": None,
        "goods_in_type": "Pallet",
        "lines": 2,
        "goods_qty": Decimal("45"),
        "qty_units": Decimal("30"),
        "date_booked": None,
        "asn_number": "26000059",
        "document_name": "MAEU275448374_HBL.pdf",
        "package_count": 948,
        "package_type": "CASES",
        "container_size": "40",
    }

    class _Conn:
        def execute(self, statement):
            assert "inbound asn billing" in str(statement)

            class _Result:
                def mappings(self):
                    return [
                        {**shared, "id": 2250, "po_reference": "26000059-OI-00011"},
                        {
                            **shared,
                            "id": 2264,
                            "po_reference": "26000059-OI-00012",
                            "lines": 3,
                            "goods_qty": Decimal("59"),
                            "qty_units": Decimal("59"),
                        },
                    ]

            return _Result()

    first, second = fetch_inbound_asn_billing(_Conn())["asns"]
    assert first["containerSize"] == "40"
    assert first["packageType"] == "CASES"
    assert first["packageCount"] == 948
    assert second["lines"] == 3
    assert second["goodsQty"] == 59
    assert second["qtyUnits"] == 59
    assert second["poReference"] == "26000059-OI-00012"
    assert second["billOfLading"] == "MAEU275448374"
    assert second["containerSize"] is None
    assert second["packageType"] is None
    assert second["packageCount"] is None


def test_inbound_billing_keeps_only_the_filtered_month():
    from datetime import datetime, timezone

    from services.automations.import_documents.queries import fetch_inbound_asn_billing

    shared = {
        "client": "LANDERS",
        "status": "BOOKEDIN",
        "warehouse": None,
        "supplier": None,
        "estimated_delivery": None,
        "comments": None,
        "goods_in_type": None,
        "lines": 1,
        "goods_qty": Decimal("1"),
        "qty_units": Decimal("1"),
        "asn_number": "26000045",
        "document_name": "MAEU275448374_HBL.pdf",
        "package_count": 10,
        "package_type": "CASES",
        "container_size": "40",
        "po_reference": "26000045-OI-00011",
    }

    class _Conn:
        def execute(self, statement):
            class _Result:
                def mappings(self):
                    return [
                        {**shared, "id": 1, "date_booked": datetime(2026, 7, 18, tzinfo=timezone.utc)},
                        {**shared, "id": 2, "asn_number": "26000080", "date_booked": datetime(2026, 10, 20, 15, tzinfo=timezone.utc)},
                    ]

            return _Result()

    rows = fetch_inbound_asn_billing(_Conn(), year=2026, month=10)["asns"]
    assert [row["id"] for row in rows] == [2]


def test_return_without_a_document_is_invoiced():
    from services.automations.import_documents.queries import fetch_inbound_asn_billing

    class _Conn:
        def execute(self, statement):
            class _Result:
                def mappings(self):
                    return [
                        {
                            "id": 9,
                            "client": "LANDERS",
                            "status": "BOOKEDIN",
                            "warehouse": None,
                            "supplier": None,
                            "po_reference": "RETORNOS 10/26/2026",
                            "estimated_delivery": None,
                            "comments": None,
                            "goods_in_type": "Carton",
                            "lines": 26,
                            "goods_qty": Decimal("72"),
                            "qty_units": Decimal("72"),
                            "date_booked": None,
                            "asn_number": None,
                            "document_name": None,
                            "package_count": None,
                            "package_type": None,
                            "container_size": None,
                        }
                    ]

            return _Result()

    row = fetch_inbound_asn_billing(_Conn())["asns"][0]
    assert row["status"] == "Invoiced"
    assert row["lines"] == 26
    assert row["goodsQty"] == 72
    assert row["qtyUnits"] == 72
    assert row["billOfLading"] is None
    assert row["packageCount"] is None


def test_inbound_without_a_document_stays_pending_when_it_is_not_a_return():
    from services.automations.import_documents.queries import fetch_inbound_asn_billing

    class _Conn:
        def execute(self, statement):
            class _Result:
                def mappings(self):
                    return [
                        {
                            "id": 11,
                            "client": "LANDERS",
                            "status": "BOOKEDIN",
                            "warehouse": None,
                            "supplier": None,
                            "po_reference": "26000090-OI-00011",
                            "estimated_delivery": None,
                            "comments": None,
                            "goods_in_type": "FortyFtContainer",
                            "lines": 2,
                            "goods_qty": Decimal("1"),
                            "qty_units": Decimal("40"),
                            "date_booked": None,
                            "asn_number": None,
                            "document_name": None,
                            "package_count": None,
                            "package_type": None,
                            "container_size": None,
                        }
                    ]

            return _Result()

    row = fetch_inbound_asn_billing(_Conn())["asns"][0]
    assert row["status"] == "Pending"
    assert row["billOfLading"] is None


def test_bill_of_lading_number_ignores_asn_and_generic_names():
    from services.automations.import_documents.queries import bill_of_lading_number

    assert bill_of_lading_number("LSDANGB26052587 HBL draft.pdf") == "LSDANGB26052587"
    assert bill_of_lading_number("BL LANDERS - OI 26000059.PDF", "26000059") is None
    assert bill_of_lading_number("MULTBL LANDERS.PDF") is None


def test_fetch_asns_filters_and_puts_asn_first():
    from services.automations.import_documents.queries import fetch_asns

    conn = _FakeConn({})
    fetch_asns(conn, days=7, status="needs_review", search=" 2600 ")
    sql, params = conn.queries[0]
    assert sql.strip().startswith("SELECT asn_number")
    assert params["status"] == "needs_review"
    assert params["search"] == "%2600%"
