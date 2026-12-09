"""Re-export temporal. Preferir ``qct.modules.transport.infrastructure.schema_requirements``."""

from __future__ import annotations

from qct.modules.transport.infrastructure.schema_requirements import (  # noqa: F401
    ALL_TRANSPORT_REQUIREMENT_GROUPS,
    PRIMUS_API,
    PRIMUS_API_EXTRACT,
    PRIMUS_OPEN_CLOSED,
    PRIMUS_QUOTES,
    PRIMUS_SHIPMENTS,
    PRIMUS_SHIPMENTS_ANALYTICS,
    QUICKAPP_QUOTES,
    require_transport_relations,
)
