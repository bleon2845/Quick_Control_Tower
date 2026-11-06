"""Números ASN (orden de importación "OI") escritos en un asunto o texto.

Formas reconocidas:
- ``OI 26000038-26000041``             → 26000038, 26000041
- ``OI 26000031 LANDERS - OI 26000032`` → 26000031, 26000032
- ``OI-26000041/38`` (abreviado)        → 26000041, 26000038

Un número abreviado completa los últimos dígitos del número anterior.
"""

from __future__ import annotations

import re

_MIN_ASN_DIGITS = 6
_MIN_SUFFIX_DIGITS = 2

# "OI" como palabra, separador opcional y el primer número completo.
_OI_PATTERN = re.compile(rf"(?<![A-Z0-9])OI[\s#:.\-]*(\d{{{_MIN_ASN_DIGITS},}})(?!\d)")
# Números siguientes unidos con "-" o "/" (no seguidos de letras, p. ej. "- 1X20").
_NEXT_PATTERN = re.compile(r"\s*[-/]\s*(\d+)(?![\dA-Z])")


def extract_asn_numbers(text: str) -> list[str]:
    """ASN en el orden en que aparecen, sin repetidos."""
    upper = (text or "").upper()
    found: list[str] = []
    for match in _OI_PATTERN.finditer(upper):
        first = match.group(1)
        numbers = [first]
        position = match.end()
        while True:
            following = _NEXT_PATTERN.match(upper, position)
            if following is None:
                break
            digits = following.group(1)
            if len(digits) == len(first):
                numbers.append(digits)
            elif _MIN_SUFFIX_DIGITS <= len(digits) < len(first):
                numbers.append(first[: len(first) - len(digits)] + digits)
            else:
                break
            position = following.end()
        for number in numbers:
            if number not in found:
                found.append(number)
    return found
