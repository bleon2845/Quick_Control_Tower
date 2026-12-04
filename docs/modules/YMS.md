# YMS — Yard & Docks

> **Estado:** en construcción (fase A: dominio). ADR: [`docs/architecture/adr/0001-modulo-yms.md`](../architecture/adr/0001-modulo-yms.md).
> **UI:** `/platform/warehouse/yms` (menú Warehouse → Operate → Yard & Docks).

## 1. Propósito

Agendar la recepción de vehículos y controlar el uso de los muelles en las bodegas de Quick. Es el inicio de la operación: después viene Receiving. La primera entrega cubre solicitudes, citas confirmadas y la agenda de muelles.

## 2. Usuarios

| Actor | Qué hace |
|---|---|
| Cliente (`user_type = client`) | Ve solo sus citas; crea solicitudes (`create_request`). Entra a Warehouse por Inbound, no por YMS. |
| Personal (transporte / warehouse) | Crea citas confirmadas o solicitudes; opera la agenda; más adelante aprueba, reprograma, check-in, muelle, cierre. |
| Supervisor / admin | Asigna features por usuario en Settings → Users; `configure` y `revert_status` no van a ningún perfil por defecto. |

Si el `client_shortname` del usuario no tiene fila en `yms.client`, la API responde 403 y la web muestra: *Your company is not set up for dock appointments yet. Contact Quick.*

## 3. Glosario

| Término | Definición |
|---|---|
| Site | Bodega YMS (`Miami Fulfillment`, `Miami In & Out`) |
| Dock | Muelle físico; dirección inbound, outbound o both; activo o fuera de servicio |
| Appointment | Cita o solicitud; número público estable `APT-YY-NNNNN` |
| Requested | Solicitud aún no confirmada; sin muelle asignado |
| Suggested dock | Muelle propuesto al confirmar; se confirma al llegar (`dock_in`) |
| Arrived late | Marca booleana en el check-in; **no** es un estado |
| Status log | Bitácora inmutable de cambios de estado (incluye retrocesos) |
| Schedule change | Bitácora inmutable de reprogramaciones |

## 4. Sitios y modos

| Sitio | Modo | Notas |
|---|---|---|
| Miami Fulfillment | `mintsoft_wms` | Reglas ASN Mintsoft se definirán al integrar |
| Miami In & Out | `crossdock` | Probablemente no crea ASN en Mintsoft |

Zona horaria operativa: `America/New_York`. La base guarda `TIMESTAMPTZ` en UTC. Un vehículo por muelle a la vez.

## 5. Máquina de estados

```text
requested → confirmed → arrived → at_dock → completed
Finales: rejected | cancelled | no_show
```

| Desde | Acción | Hasta |
|---|---|---|
| — | create | requested (solicitud) o confirmed (cita del personal) |
| requested | confirm | confirmed |
| requested | reject | rejected |
| requested | modify / reschedule | requested |
| requested | cancel | cancelled |
| confirmed | modify / reschedule | confirmed |
| confirmed | cancel | cancelled |
| confirmed | mark_no_show | no_show |
| confirmed | check_in | arrived |
| arrived | dock_in | at_dock |
| at_dock | complete | completed |

**Revert** (feature `revert_status`, motivo obligatorio): un paso atrás sobre el último cambio real de estado (modify y reschedule no cuentan); no se deshace un revert; para avanzar de nuevo se usa la acción normal. Al revivir una cita (por ejemplo cancelled→confirmed o completed→at_dock), la aplicación revalida choque de muelle y ventana con `lock_dock`. Queda una fila más con `is_revert = true`. `allowed_actions` no incluye revert; la API usa `can_revert(status, changes)` junto con el permiso.

Acciones con motivo obligatorio: `reject`, `reschedule`, `cancel`, `mark_no_show`, `revert`.

Tolerancias por defecto en dominio (sobreescribibles por parámetro; luego saldrán de la config del sitio):

- `LATE_TOLERANCE_MINUTES = 15`
- `NO_SHOW_AFTER_MINUTES = 30`

## 6. Tiempo de muelle e identidad

- Duración e inicio en múltiplos de 15 minutos (mínimo 15, sin máximo).
- La grilla 15 / 30 / 60 es solo visual.
- El número `APT-YY-NNNNN` y el `id` interno **nunca** cambian (tampoco al reprogramar ni mientras es solicitud).
- Cada cambio de estado y cada reprogramación quedan en bitácoras inmutables.
- `reschedule_count` sube en cada reprogramación; el historial no se borra.
- Optimistic concurrency: `version` / `expected_version` → 409.

## 7. Referencias, notificaciones y permisos

- Una cita = un cliente; varias referencias (ASN, PO, BL, booking, contenedor).
- Destinatarios: correos de la solicitud + contactos `yms.client_contact` (no `customer_quickbooks`).
- Features en `app_feature_catalog` con `page_key = yms`, todas con `admin_only = false`. La migración 134 solo hace UPSERT del catálogo; no rellena `app_user_feature_access`. Los clientes reciben `view_board` y `create_request` vía `CLIENT_DEFAULT_FEATURES` en código (fase C).

## 8. Fases futuras (fuera de esta entrega)

Bandeja de solicitudes, carga por archivo, portal del cliente, configuración YMS, pantalla de permisos, Outbox y correos, Mintsoft (leer/crear ASN), agente de correo, CCTV (actor `device`, placa con confianza), KPI en analytics, mapa 3D, ejecución UI de approve/reject/reschedule/check-in/dock/complete/no-show/revert.

## 9. Base de datos (Fase B)

Esquema `yms` en `scripts/133_yms_schema.sql` (idempotente). Catálogo de features en `134_yms_feature_catalog.sql`. Semilla de sitios y muelles: `135` (pendiente de datos de Operaciones).

| Tabla | Rol |
|---|---|
| `yms.site` | Sitio (timezone ET, modo mintsoft_wms/crossdock, tolerancias late/no-show) |
| `yms.dock` | Muelle por sitio (`inbound`/`outbound`/`both`); UNIQUE `(site_id, id)` para FK compuesta |
| `yms.operating_window` | Una ventana por día de la semana (0=lun … 6=dom) |
| `yms.reason_code` | Motivos por acción (reject, cancel, reschedule, mark_no_show, revert) |
| `yms.client` | Cliente YMS; `shortname` = `client_shortname` del usuario; `mintsoft_client_id` sin FK |
| `yms.client_contact` | Contactos con email en minúsculas |
| `yms.appointment` | Cita; número `APT-YY-NNNNN`; borrado lógico; `version` optimista; FK compuestas `(site_id, suggested_dock_id)` y `(site_id, dock_id)` → `yms.dock` (MATCH SIMPLE) |
| `yms.appointment_reference` | Referencias asn/po/bl/booking/container |
| `yms.appointment_status_log` | Append-only (trigger prohíbe UPDATE/DELETE); FK a reason_code |
| `yms.appointment_schedule_change` | Append-only; historial de reprogramaciones |
| `yms.appointment_number_counter` | Contador por año (`year` PK) |

Año del número: el de la creación en `America/New_York`. Lo calcula quien llama a `AppointmentRepository.next_number(year)` (no el repositorio).

`AppointmentRepository.get` lanza `AppointmentNotFound` si el número no existe o está borrado. Los read models (`SqlCatalogReadModel`, `SqlAppointmentReadModel`) reciben `SqlUnitOfWork` y usan `uow.connection`, como warehouse.

Features `page_key='yms'` (14 filas, `admin_only=false`). El `href` no puede ser NULL: `view_board` → `/platform/warehouse/yms`, `create_request` → `/platform/warehouse/yms/new`, el resto de features de acción → `/platform/warehouse/yms` (misma ruta de tablero; la UI filtra por permiso, no por href).

## 10. Código

| Capa | Ruta |
|---|---|
| Dominio | `qct/modules/yms/domain/` |
| Aplicación | `qct/modules/yms/application/` |
| Infraestructura | `qct/modules/yms/infrastructure/` (repos y read models sobre UoW) |
| HTTP | `qct/modules/yms/interface/http.py` (prefijo `/yms`) |
| Frontend | `web/src/features/yms/` |
| SQL | `scripts/133_yms_schema.sql`, `134_yms_feature_catalog.sql` (seed sitios: 135, pendiente) |

## 11. Patrones de UI

- **Estado de la cita**, mismos colores en agenda, lista, tablet y mapa 3D:
  - `requested`: info, borde punteado;
  - `confirmed`: `y-soft` / `y-ink`;
  - `arrived`: `warn` / wash-amber;
  - `at_dock`: `th-bg` con texto amarillo y minutos visibles;
  - `completed`: `s3` / `t2`;
  - `no_show`, `cancelled`, `rejected`: `neg` / wash-hot.
  - “Late” es un anillo rojo de 2 px sobre el estado, no un estado. “↻N” marca reprogramaciones.
- **Estado vivo del muelle** (lo calcula el backend; la UI solo pinta):
  - `free`: `pos` / wash-pos;
  - `reserved`: `y-soft`;
  - `in_operation`: tinta + minutos;
  - `over_time`: tinta + borde `neg`;
  - `out_of_service`: rayado neutro.
- La línea de estados muestra fecha, hora y duración de cada tramo; los retrocesos se ven como tales.
- Acciones visibles = `allowed_actions` de la API; la API valida otra vez.
- Cada acción envía `expected_version`. Ante 409: *Someone changed this appointment. Reload.*
- Reject, cancel, reschedule, no-show y revert usan modal con motivo obligatorio. Reschedule exige nueva fecha y hora.
- Horas siempre en ET con `Intl.DateTimeFormat` y `timeZone: "America/New_York"`. La API envía UTC y opciones de horario.
- Grilla 15/30/60 solo visual; reservas en pasos de 15 min.
- Sin cálculos de negocio en el navegador.
- Vista de patio (futuro): botones de 56 px, una acción principal por muelle.
- Cliente en el formulario: *Quick will review this request. You can follow its status in Yard & Docks.*
- Privacidad cliente: agenda, KPI, laterales y detalle solo con citas propias; slots sin código de muelle ni ocupación ajena.
