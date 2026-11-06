"""Lectura del tamaño de contenedor. No llama a Claude ni exige base de datos."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from services.automations.claude_client import ClaudeJsonResult, ClaudeUsage
from services.automations.container_size.decision import (
    ACCEPTED,
    NEEDS_REVIEW,
    ContainerSizeExtraction,
    clean_extraction,
    fill_missing_packages,
    packages_from_text,
    review_issues,
    review_status,
)
from services.automations.container_size.pdf_reader import PdfContent, read_pdf_content
from services.automations.container_size.run import (
    extract_container_size,
    run_container_size,
)
from services.automations.container_size.store import (
    DUPLICATE,
    ERROR,
    ContainerSizeRecord,
    DuplicateContainerSize,
    NewRun,
    PostgresContainerSizeStore,
)

_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE = _ROOT / "data" / "MAEU275448374_HBL.pdf"


class _MemoryStore:
    def __init__(self) -> None:
        self.by_hash: dict[str, ContainerSizeRecord] = {}
        self.runs: list[NewRun] = []

    def find_by_hash(self, source_sha256: str) -> ContainerSizeRecord | None:
        return self.by_hash.get(source_sha256)

    def insert(self, record: ContainerSizeRecord, run: NewRun) -> int:
        if record.source_sha256 in self.by_hash:
            raise DuplicateContainerSize(record.source_sha256)
        self.by_hash[record.source_sha256] = record
        self.runs.append(run)
        return len(self.runs)

    def insert_run(self, run: NewRun) -> int:
        self.runs.append(run)
        return len(self.runs)


class _Client:
    def __init__(self, extraction: ContainerSizeExtraction) -> None:
        self.extraction = extraction
        self.calls: list[dict[str, object]] = []

    def complete_json(self, **kwargs: object) -> ClaudeJsonResult[ContainerSizeExtraction]:
        self.calls.append(kwargs)
        return ClaudeJsonResult(
            output=self.extraction,
            usage=ClaudeUsage(model="claude-test", input_tokens=20, output_tokens=5),
        )


_PORTS = {
    "origin_port": "YANTIAN",
    "origin_country": "CN",
    "destination_port": "MIAMI",
    "destination_country": "US",
}


def _full(size: str | None, confidence: float, **extra: object) -> ContainerSizeExtraction:
    return ContainerSizeExtraction(
        container_size=size, confidence=confidence, **{**_PORTS, **extra}
    )


def _pdf(tmp_path: Path) -> Path:
    path = tmp_path / "notice.pdf"
    path.write_bytes(b"%PDF-1.4 sample")
    return path


def test_review_accepts_clear_40() -> None:
    status = review_status(_full("40", 0.8))
    assert status == ACCEPTED


def test_review_holds_low_confidence() -> None:
    status = review_status(_full("40", 0.79))
    assert status == NEEDS_REVIEW


def test_review_holds_missing_size() -> None:
    status = review_status(_full(None, 0.99))
    assert status == NEEDS_REVIEW


def test_schema_rejects_other_sizes() -> None:
    with pytest.raises(ValidationError):
        ContainerSizeExtraction.model_validate(
            {"container_size": "45", "confidence": 0.9}
        )


def test_sample_pdf_exposes_equipment_text() -> None:
    if not _SAMPLE.is_file():
        pytest.skip("PDF de ejemplo no está en data/")
    content = read_pdf_content(_SAMPLE)
    assert "40HQ" in content.text
    # Las columnas quedan alineadas: el puerto aparece en el texto.
    assert "YANTIAN,CHINA" in content.text
    # Siempre va la imagen de la primera página.
    assert len(content.images) == 1


def test_short_pdf_is_rendered_as_image(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class _Image:
        def save(self, buffer: object, format: str) -> None:
            buffer.write(b"png-bytes")  # type: ignore[attr-defined]

    class _Page:
        def extract_text(self, **_kwargs: object) -> str:
            return "x"

        def to_image(self, resolution: int) -> "_Page":
            assert resolution == 120
            return self

        @property
        def original(self) -> _Image:
            return _Image()

    class _Pdf:
        pages = [_Page()]

        def __enter__(self) -> "_Pdf":
            return self

        def __exit__(self, *args: object) -> bool:
            return False

    import pdfplumber

    monkeypatch.setattr(pdfplumber, "open", lambda path: _Pdf())
    content = read_pdf_content(tmp_path / "scan.pdf")
    assert content.text == ""
    assert content.images == (b"png-bytes",)


def test_extract_sends_document_text_and_accepts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "services.automations.container_size.run.read_pdf_content",
        lambda path: PdfContent(text="EQUIPMENT 1X40HQ", images=()),
    )
    monkeypatch.setattr(
        "services.automations.container_size.run.estimate_cost_usd",
        lambda usage: Decimal("0.010000"),
    )
    client = _Client(_full("40", 0.95, origin_port=" yantian ", package_count=1283))
    outcome = extract_container_size(_pdf(tmp_path), client=client)  # type: ignore[arg-type]

    assert outcome.container_size == "40"
    assert outcome.origin_port == "YANTIAN"
    assert outcome.package_count == 1283
    assert outcome.review_status == ACCEPTED
    assert outcome.estimated_cost_usd == Decimal("0.010000")
    prompt = str(client.calls[0]["prompt"])
    assert "DOCUMENTO" in prompt
    assert "1X40HQ" in prompt
    assert client.calls[0]["images"] is None


def test_extract_without_content_skips_the_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "services.automations.container_size.run.read_pdf_content",
        lambda path: PdfContent(text="", images=()),
    )
    client = _Client(ContainerSizeExtraction(container_size="20", confidence=1))
    outcome = extract_container_size(_pdf(tmp_path), client=client)  # type: ignore[arg-type]

    assert outcome.review_status == NEEDS_REVIEW
    assert outcome.container_size is None
    assert client.calls == []


def test_run_saves_accepted_size_without_document_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "services.automations.container_size.run.read_pdf_content",
        lambda path: PdfContent(text="PRIVATE-BODY 1X20GP", images=()),
    )
    client = _Client(_full("20", 0.9))
    store = _MemoryStore()
    outcome = run_container_size(
        _pdf(tmp_path),
        client=client,  # type: ignore[arg-type]
        store=store,
    )

    assert outcome.container_size == "20"
    assert outcome.review_status == ACCEPTED
    saved = store.by_hash[outcome.source_sha256]
    assert saved.container_size == "20"
    assert saved.destination_port == "MIAMI"
    assert store.runs[0].output["origin_country"] == "CN"
    assert "PRIVATE-BODY" not in str(store.runs[0].output)


def test_run_duplicate_does_not_call_the_model(tmp_path: Path) -> None:
    path = _pdf(tmp_path)
    store = _MemoryStore()
    import hashlib

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    store.by_hash[digest] = ContainerSizeRecord(
        source_sha256=digest,
        source_name=path.name,
        container_size="40",
        confidence=0.91,
        review_status=ACCEPTED,
    )
    client = _Client(ContainerSizeExtraction(container_size="20", confidence=1))
    outcome = run_container_size(path, client=client, store=store)  # type: ignore[arg-type]

    assert outcome.duplicate is True
    assert outcome.container_size == "40"
    assert client.calls == []
    assert store.runs[0].status == DUPLICATE


def test_run_records_error_and_reraises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "services.automations.container_size.run.read_pdf_content",
        lambda path: PdfContent(text="1X40HQ", images=()),
    )

    class _Broken:
        def complete_json(self, **kwargs: object) -> ClaudeJsonResult[ContainerSizeExtraction]:
            raise RuntimeError("claude-down")

    store = _MemoryStore()
    with pytest.raises(RuntimeError, match="claude-down"):
        run_container_size(_pdf(tmp_path), client=_Broken(), store=store)  # type: ignore[arg-type]
    assert store.runs[0].status == ERROR
    assert store.runs[0].error_message == "claude-down"


def test_postgres_insert_binds_parameters() -> None:
    class _Result:
        def scalar_one(self) -> int:
            return 4

        def mappings(self) -> "_Result":
            return self

        def first(self) -> None:
            return None

    class _Conn:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, object] | None]] = []

        def execute(self, statement: object, params: dict[str, object] | None = None) -> _Result:
            self.calls.append((str(statement), params))
            return _Result()

    conn = _Conn()

    class _Begin:
        def __enter__(self) -> _Conn:
            return conn

        def __exit__(self, *args: object) -> bool:
            return False

    store = PostgresContainerSizeStore(begin=lambda: _Begin())
    assert store.find_by_hash("abc") is None
    run_id = store.insert(
        ContainerSizeRecord("abc", "file.pdf", "40", 0.95, ACCEPTED),
        NewRun(
            status=ACCEPTED,
            source_name="file.pdf",
            output={"container_size": "40"},
            error_message=None,
            duration_ms=10,
            input_tokens=1,
            output_tokens=1,
            estimated_cost_usd=None,
            triggered_by="manual",
        ),
    )
    assert run_id == 4
    joined = " ".join(sql for sql, _params in conn.calls)
    assert "automation_container_size" in joined
    saved = conn.calls[-1][1]
    assert saved is not None
    assert saved["container_size"] == "40"
    assert saved["source_sha256"] == "abc"


def test_postgres_unique_violation_is_duplicate() -> None:
    class _Conn:
        def execute(self, statement: object, params: dict[str, object] | None = None) -> object:
            sql = str(statement)
            if "INSERT INTO automation_container_size" in sql:
                raise IntegrityError("stmt", params, Exception("unique constraint"))

            class _Result:
                def scalar_one(self) -> int:
                    return 1

            return _Result()

    class _Begin:
        def __enter__(self) -> _Conn:
            return _Conn()

        def __exit__(self, *args: object) -> bool:
            return False

    store = PostgresContainerSizeStore(begin=lambda: _Begin())
    with pytest.raises(DuplicateContainerSize):
        store.insert(
            ContainerSizeRecord("abc", "file.pdf", "20", 0.9, ACCEPTED),
            NewRun(ACCEPTED, "file.pdf", {}, None, 1, 0, 0, None, "manual"),
        )


def test_review_holds_missing_ports() -> None:
    extraction = ContainerSizeExtraction(container_size="40", confidence=0.95)
    assert review_issues(extraction) == ["sin puerto de origen", "sin puerto de destino"]


def test_glued_carton_count_is_read_from_the_document() -> None:
    text = "UNIVERSAL/ESTRELLA 1283CARTONS 1X40HQ(FCL)\nMCDU5035020/40HQ/1283CARTONS/8211.42KGS"
    assert packages_from_text(text) == (1283, "CARTONS")
    filled = fill_missing_packages(_full("40", 0.9, package_count=None, package_type=None), text)
    assert filled.package_count == 1283
    assert filled.package_type == "CARTONS"
    kept = fill_missing_packages(_full("40", 0.9, package_count=720, package_type="CASES"), text)
    assert kept.package_count == 720


def test_package_count_is_optional() -> None:
    assert review_status(_full("40", 0.9, package_count=None)) == ACCEPTED


def test_invalid_country_code_goes_to_review() -> None:
    extraction = clean_extraction(_full("40", 0.9, origin_country="China"))
    assert review_issues(extraction) == ["país de origen no válido"]


def test_clean_extraction_normalizes_text() -> None:
    raw = _full("20", 0.9, origin_city="  shen  zhen ", package_type="", package_count=0)
    cleaned = clean_extraction(raw)
    assert cleaned.origin_city == "SHEN ZHEN"
    assert cleaned.package_type is None
    assert cleaned.package_count is None
