"""Correos de notificación."""

from __future__ import annotations

import re
from dataclasses import dataclass

from qct.modules.yms.domain.errors import InvalidEmail

_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


@dataclass(frozen=True, slots=True)
class EmailAddress:
    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if not normalized or not _EMAIL.match(normalized):
            raise InvalidEmail(f"invalid email: {self.value!r}")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value


def merge_recipients(*groups: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Une correos sin duplicar y conserva el orden de aparición."""
    seen: set[str] = set()
    result: list[str] = []
    for group in groups:
        for raw in group:
            address = EmailAddress(raw).value
            if address in seen:
                continue
            seen.add(address)
            result.append(address)
    return tuple(result)
