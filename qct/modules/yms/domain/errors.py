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

    def __init__(self, message: str, *, busy_with: str | None = None) -> None:
        self.busy_with = busy_with
        super().__init__(message)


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


class DockNotFound(YmsError):
    """El muelle no existe en el sitio."""


class ClosureNotFound(YmsError):
    """El cierre no existe en el sitio."""


class ClientRequired(YmsError):
    """El personal debe indicar client_id."""


class SiteClosed(YmsError):
    """El sitio está cerrado ese día (festivo o cierre manual)."""


class ActiveAppointmentsConflict(YmsError):
    """Hay citas activas que chocan con el cambio de configuración."""

    def __init__(self, numbers: tuple[str, ...], message: str | None = None) -> None:
        self.numbers = numbers
        super().__init__(
            message
            or (
                "Active appointments would be affected: "
                + ", ".join(numbers)
            )
        )


class ConfigVersionConflict(YmsError):
    """Otro actor cambió la configuración del sitio."""

    def __init__(self) -> None:
        super().__init__("Someone changed this configuration. Reload.")


class ClosureAlreadyExists(YmsError):
    """Ya hay un cierre en esa fecha para el sitio."""


class DockCodeExists(YmsError):
    """El código de muelle ya existe en el sitio."""


class OutOfServiceNoteRequired(YmsError):
    """Desactivar un muelle exige nota de fuera de servicio."""


class InvalidConfig(YmsError):
    """La configuración del sitio no es válida."""
