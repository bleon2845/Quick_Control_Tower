"""Correo entrante vía Microsoft Graph (solo lectura)."""

from services.automations.mail.graph_client import (
    GraphAuthError,
    GraphConfig,
    GraphMailClient,
)

__all__ = ["GraphAuthError", "GraphConfig", "GraphMailClient"]
