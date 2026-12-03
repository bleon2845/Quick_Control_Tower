"""Sitio YMS y modo de operación."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from zoneinfo import ZoneInfo


class SiteMode(str, Enum):
    MINTSOFT_WMS = "mintsoft_wms"
    CROSSDOCK = "crossdock"


@dataclass(frozen=True, slots=True)
class Site:
    id: int
    code: str
    name: str
    timezone: ZoneInfo
    mode: SiteMode
    is_active: bool = True

    def requires_mintsoft_asn(self) -> bool:
        """Provisional: solo el modo WMS exige ASN en Mintsoft."""
        return self.mode is SiteMode.MINTSOFT_WMS
