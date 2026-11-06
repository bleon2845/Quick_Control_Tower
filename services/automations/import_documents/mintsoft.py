"""Valida que los ASN del asunto existen en Mintsoft (tabla ``mintsoft_asn_list``).

El número del asunto es el inicio de la referencia PO: 26000038 → ``26000038-OI-00011``.
Un mismo número puede tener varios ASN en Mintsoft (por ejemplo, 26000059 → 2250 y 2264).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import bindparam, text


@dataclass(frozen=True)
class MintsoftAsn:
    asn_number: str
    asn_ids: tuple[int, ...]
    client_short_name: str | None


class AsnLookup(Protocol):
    def find(self, numbers: Sequence[str]) -> dict[str, MintsoftAsn]: ...


_FIND_SQL = text(
    """
    SELECT split_part(po_reference, '-', 1) AS asn_number,
           asn_id,
           client_short_name
    FROM mintsoft_asn_list
    WHERE split_part(po_reference, '-', 1) IN :numbers
    GROUP BY 1, 2, 3
    ORDER BY 1, 2
    """
).bindparams(bindparam("numbers", expanding=True))


class PostgresAsnLookup:
    def __init__(self, connect: Any = None) -> None:
        if connect is None:
            from services.database import engine

            connect = engine.connect
        self._connect = connect

    def find(self, numbers: Sequence[str]) -> dict[str, MintsoftAsn]:
        wanted = [str(n).strip() for n in numbers if str(n).strip()]
        if not wanted:
            return {}
        with self._connect() as conn:
            rows = conn.execute(_FIND_SQL, {"numbers": wanted}).mappings().all()
        return group_rows(rows)


def group_rows(rows: Sequence[Any]) -> dict[str, MintsoftAsn]:
    ids: dict[str, list[int]] = {}
    clients: dict[str, str | None] = {}
    for row in rows:
        number = str(row["asn_number"])
        ids.setdefault(number, [])
        asn_id = int(row["asn_id"])
        if asn_id not in ids[number]:
            ids[number].append(asn_id)
        clients.setdefault(number, row["client_short_name"])
    return {
        number: MintsoftAsn(
            asn_number=number, asn_ids=tuple(asn_ids), client_short_name=clients.get(number)
        )
        for number, asn_ids in ids.items()
    }
