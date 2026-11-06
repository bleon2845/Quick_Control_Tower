import pytest

from services.automations.mail.asn import extract_asn_numbers


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        (
            "Fw: DOCUMENTOS IMPORTACIÓN // OI 26000038-26000041 // KITCHEN - LANDERS USA // 1X20 STD",
            ["26000038", "26000041"],
        ),
        ("DOCUMENTOS IMPORTACIÓN OI 26000031 LANDERS - OI 26000032", ["26000031", "26000032"]),
        (
            "DOCUMENTOS IMPORTACIÓN OI 26000049 LANDERS - OI 26000050 INCAMETAL",
            ["26000049", "26000050"],
        ),
        ("OI 26000022-26000023 // KITCHEN", ["26000022", "26000023"]),
        # Forma abreviada del PDF: "/38" completa los últimos dígitos.
        ("OI-26000041/38", ["26000041", "26000038"]),
        ("oi 26000010", ["26000010"]),
        ("OI 26000038 - OI 26000038", ["26000038"]),
    ],
)
def test_extract_asn_numbers(subject, expected):
    assert extract_asn_numbers(subject) == expected


@pytest.mark.parametrize(
    "subject",
    [
        "DOCUMENTOS IMPORTACIÓN sin número",
        "NOI 26000038",  # "OI" dentro de otra palabra
        "OI 1234",  # número demasiado corto
        "",
    ],
)
def test_no_asn(subject):
    assert extract_asn_numbers(subject) == []


def test_container_hint_is_not_a_suffix():
    # "- 1X20" no es un ASN abreviado.
    assert extract_asn_numbers("OI 26000038-26000041 - 1X20 STD") == ["26000038", "26000041"]
