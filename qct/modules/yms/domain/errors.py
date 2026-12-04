"""Errores de dominio de YMS."""

from __future__ import annotations


class YmsError(Exception):
    """Error base del módulo YMS."""


class InvalidTransition(YmsError):
    """La acción no está permitida desde el estado actual."""


class InvalidSlot(YmsError):
    """El horario no cumple las reglas de 15 minutos o es inválido."""


class NonexistentLocalTime(YmsError):
    """La hora local no existe (salto de horario de verano)."""


class OutsideOperatingWindow(YmsError):
    """El horario cae fuera de la ventana de operación del sitio."""


class DockNotAvailable(YmsError):
    """El muelle no puede atender la cita o está ocupado."""


class ReasonRequired(YmsError):
    """La acción exige un motivo."""


class InvalidEmail(YmsError):
    """El correo no es válido."""


class DirectionNotEnabled(YmsError):
    """La dirección de operación aún no está habilitada."""


class InvalidTimeline(YmsError):
    """El evento es anterior al último evento de la cita."""


class NothingToRevert(YmsError):
    """No hay un paso anterior al que volver."""


class VersionConflict(YmsError):
    """La versión esperada no coincide (otro actor cambió la cita)."""


class AppointmentNotFound(YmsError):
    """La cita no existe o está borrada lógicamente."""


class SiteNotFound(YmsError):
    """El sitio YMS no existe."""


class ClientRequired(YmsError):
    """El personal debe indicar client_id."""


class SiteClosed(YmsError):
    """El sitio está cerrado ese día (festivo o cierre manual)."""
