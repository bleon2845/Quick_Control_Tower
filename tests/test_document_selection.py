import pytest

from services.automations.container_size.document_selection import (
    BY_NAME,
    BY_TEXT,
    name_rank,
    select_bills_of_lading,
    text_rank,
)


@pytest.mark.parametrize(
    ("name", "rank"),
    [
        ("MAEU275448374_HBL (6).pdf", 2),
        ("LSDANGB26052587 HBL draft.pdf", 2),
        ("hbl-12345.PDF", 2),
        ("House B/L 555.pdf", 2),
        ("MBL_MAEU123.pdf", 1),
        ("BL 123.pdf", 1),
        ("Bill of Lading.pdf", 1),
        ("B-L draft.pdf", 1),
        ("MULTBL LANDERS - OI 26000049.PDF", 1),
        ("MULTBL INCAMETAL.PDF", 1),
        ("BL LANDERS - OI 26000059.PDF", 1),
        ("BK 9065724.PDF", 0),
        ("Lista_de_empaque_factura_IEX106.pdf", 0),
        ("Commercial Invoice.pdf", 0),
        ("Packing List.pdf", 0),
        ("TABLE.pdf", 0),
        ("BLUEJAY.pdf", 0),
    ],
)
def test_name_rank(name, rank):
    assert name_rank(name) == rank


def test_text_rank():
    assert text_rank("HOUSE BILL OF LADING  No. 123") == 2
    assert text_rank("Bill of Lading for ocean transport") == 1
    assert text_rank("COMMERCIAL INVOICE") == 0


def _select(files, texts=None, calls=None):
    texts = texts or {}

    def text_of(name):
        if calls is not None:
            calls.append(name)
        return texts.get(name, "")

    return select_bills_of_lading(files, name_of=lambda n: n, text_of=text_of)


def test_name_rule_wins_and_skips_text():
    calls = []
    chosen = _select(["Invoice.pdf", "MAEU1_HBL.pdf", "MBL.pdf"], calls=calls)
    assert chosen.attachments == ["MAEU1_HBL.pdf"]
    assert chosen.rule == BY_NAME
    assert calls == []  # no descarga nada si el nombre basta


def test_text_rule_when_no_name_matches():
    texts = {"doc2.pdf": "BILL OF LADING ... PORT OF LOADING", "doc1.pdf": "INVOICE"}
    chosen = _select(["doc1.pdf", "doc2.pdf"], texts)
    assert chosen.attachments == ["doc2.pdf"]
    assert chosen.rule == BY_TEXT


def test_text_rule_prefers_house_bl():
    texts = {"a.pdf": "BILL OF LADING", "b.pdf": "HOUSE BILL OF LADING"}
    assert _select(["a.pdf", "b.pdf"], texts).attachments == ["b.pdf"]


def test_returns_every_bl_of_the_email():
    files = ["IEX106.pdf", "BL LANDERS - OI 26000059.PDF", "BL INCAMETAL - OI 26000060.PDF"]
    chosen = _select(files)
    assert chosen.attachments == files[1:]
    assert chosen.rule == BY_NAME


def test_nothing_matches():
    assert _select(["Invoice.pdf"], {"Invoice.pdf": "INVOICE"}) is None
    assert _select([]) is None
