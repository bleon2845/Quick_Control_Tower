# YMS — Yard & Docks

> **Estado:** en construcción (fase E: configuración por sitio). ADR: [`docs/architecture/adr/0001-modulo-yms.md`](../architecture/adr/0001-modulo-yms.md).
> **UI:** `/platform/warehouse/yms` (agenda) y `/platform/warehouse/yms/settings` (configuración; entrada desde la agenda con feature `configure`).
> **Despliegue:** hace falta `133`–`135` más `137`–`138` (href `configure` + auditoría). Sin las relaciones exigidas la API responde **503** (no tumba el proceso).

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

Bandeja de solicitudes, carga por archivo, portal del cliente, pantalla de permisos, Outbox y correos, Mintsoft (leer/crear ASN), agente de correo, CCTV (actor `device`, placa con confianza), KPI en analytics, mapa 3D, ejecución UI de approve/reject/reschedule/check-in/dock/complete/no-show/revert.

## 9. Base de datos (Fase B)

Esquema `yms` en `scripts/133_yms_schema.sql` (idempotente). Catálogo de features en `134_yms_feature_catalog.sql`. `135_yms_dock_kind_and_closures.sql` añade `yms.dock.kind` (`dock`|`ramp`) y `yms.site_closure`. Semilla Miami Fulfillment: `136_yms_seed_miami_fulfillment.sql` (15 muelles + rampa, Lun–Vie 08:00–15:00, festivos desde `finance_holidays`, clientes desde `mintsoft_client`). `137_yms_configure_href.sql` apunta `yms.configure` a `/platform/warehouse/yms/settings`. `138_yms_config_audit.sql` crea `yms.config_change_log` (append-only) y `updated_by` en `yms.dock` / `yms.operating_window`. Miami In & Out queda para una migración posterior.

| Tabla | Rol |
|---|---|
| `yms.site` | Sitio (timezone ET, modo mintsoft_wms/crossdock, tolerancias late/no-show) |
| `yms.dock` | Muelle por sitio (`inbound`/`outbound`/`both`); `kind` `dock`|`ramp`; UNIQUE `(site_id, id)` para FK compuesta |
| `yms.operating_window` | Una ventana por día de la semana (0=lun … 6=dom) |
| `yms.site_closure` | Cierre por fecha (`us_holiday` o `manual`); UNIQUE `(site_id, closed_on)` |
| `yms.reason_code` | Motivos por acción (reject, cancel, reschedule, mark_no_show, revert) |
| `yms.client` | Cliente YMS; `shortname` = `client_shortname` del usuario; `mintsoft_client_id` sin FK |
| `yms.client_contact` | Contactos con email en minúsculas |
| `yms.appointment` | Cita; número `APT-YY-NNNNN`; borrado lógico; `version` optimista; FK compuestas `(site_id, suggested_dock_id)` y `(site_id, dock_id)` → `yms.dock` (MATCH SIMPLE) |
| `yms.appointment_reference` | Referencias asn/po/bl/booking/container |
| `yms.appointment_status_log` | Append-only (trigger prohíbe UPDATE/DELETE); FK a reason_code |
| `yms.appointment_schedule_change` | Append-only; historial de reprogramaciones |
| `yms.appointment_number_counter` | Contador por año (`year` PK) |
| `yms.config_change_log` | Auditoría inmutable de cambios de configuración (sección, valor anterior/nuevo, actor) |

Año del número: el de la creación en `America/New_York`. Lo calcula quien llama a `AppointmentRepository.next_number(year)` (no el repositorio).

`AppointmentRepository.get` lanza `AppointmentNotFound` si el número no existe o está borrado. Los read models (`SqlCatalogReadModel`, `SqlAppointmentReadModel`) reciben `SqlUnitOfWork` y usan `uow.connection`, como warehouse.

Features `page_key='yms'` (14 filas, `admin_only=false`). El `href` no puede ser NULL: `view_board` → `/platform/warehouse/yms`, `create_request` → `/platform/warehouse/yms/new`, `configure` → `/platform/warehouse/yms/settings`, el resto de features de acción → `/platform/warehouse/yms`. Clientes reciben `view_board` + `create_request` vía `CLIENT_DEFAULT_FEATURES` (nunca `configure`).

### Configuración por sitio (fase E)

Pantalla `/platform/warehouse/yms/settings` (botón Configuración en la agenda; sin NavLink nuevo). Requiere `require_page_access("yms")` + feature `configure` (lectura); escritura con `can_write`. Los clientes reciben 403. Cuatro secciones: horario semanal (pasos de 15 min), tolerancias, cierres/festivos (importación pura de festivos federales USA con día observado) y muelles. Optimistic concurrency con `site.updated_at` → 409 *Someone changed this configuration. Reload.* Si el cambio afectaría citas `requested`/`confirmed` futuras, 409 con lista de números y reintento con `confirm=true` (las citas no se mueven ni cancelan solas). Cada cambio queda en `yms.config_change_log`.

Reglas de configuración:

- Lista de cierres: desde hoy en la zona del sitio. Quitar un cierre pasado → 422. Muelle o cierre inexistente → 404 (`DockNotFound` / `ClosureNotFound`).
- Importar festivos USA: la preview marca `already_exists` e `is_past` (observada < hoy local); la web deshabilita ambas. Importar fecha pasada → 422. Citas activas en alguna fecha elegida → 409 + `confirm`.
- Editar muelle: conflicto (409 + `confirm`) al desactivar, al pasar a una dirección que ya no sirve inbound, o al cambiar `kind`, si hay citas activas futuras sugeridas en ese muelle.

### Endpoints (prefijo API + `/yms`)

| Método | Ruta | Feature |
|---|---|---|
| GET | `/yms/sites` | `view_board` |
| GET | `/yms/sites/{site_id}/docks` | `view_board` (solo personal) |
| GET | `/yms/clients` | `view_board` |
| GET | `/yms/reason-codes?action=` | `view_board` |
| GET | `/yms/board?site_id=&date=` | `view_board` |
| GET | `/yms/slots?site_id=&date=&duration_minutes=` | `create_request` o `create_confirmed` |
| GET | `/yms/appointments/{number}` | `view_board` |
| POST | `/yms/requests` | `create_request` (write) |
| POST | `/yms/appointments` | `create_confirmed` (write, solo personal) |
| GET | `/yms/sites/{site_id}/settings` | `configure` |
| GET | `/yms/sites/{site_id}/settings/us-holidays?year=` | `configure` |
| PUT | `/yms/sites/{site_id}/settings/weekly-hours` | `configure` (write) |
| PUT | `/yms/sites/{site_id}/settings/tolerances` | `configure` (write) |
| POST | `/yms/sites/{site_id}/settings/closures` | `configure` (write) |
| DELETE | `/yms/sites/{site_id}/settings/closures/{id}` | `configure` (write) |
| POST | `/yms/sites/{site_id}/settings/us-holidays` | `configure` (write) |
| POST | `/yms/sites/{site_id}/settings/docks` | `configure` (write) |
| PATCH | `/yms/sites/{site_id}/settings/docks/{id}` | `configure` (write) |

Entrada: `start_at` **con zona obligatoria** (`Z` u offset, p. ej. `-05:00`); sin zona → 422. Salida: horas en UTC ISO; cada respuesta incluye `site_timezone` cuando aplica.

`GET /yms/board` incluye `is_today` (la fecha pedida es hoy en la zona del sitio), `window_start_utc` / `window_end_utc` (límites UTC de la ventana de operación del día en la zona del sitio, o `null` si el sitio está cerrado ese día) y `closure_reason` (motivo del cierre en `yms.site_closure`, o `null`). Los muelles salen con `kind`; la rampa va al final. El estado vivo de muelles (`live_state`, `over_time_count`) sale de `AppointmentReadModel.live_on_site`: citas `arrived`/`at_dock` de cualquier día, `confirmed` cuyo slot contiene `now`, o `confirmed` con `start_at` en las próximas 24 h (para `next_number` en muelles `free`/`reserved`). No depende del día consultado. La web muestra el estado vivo solo si `is_today`. Citas del día, carril de solicitudes y el resto de KPI sí vienen de `board(…)`.

`GET /yms/slots` para cliente/solicitudes solo devuelve inicios con algún muelle (`kind=dock`) libre y sin ids. El personal recibe `dock_ids` y `ramp_ids`; un inicio solo con rampa libre aparece en modo confirmado. `POST /yms/requests` y `POST /yms/appointments` rechazan con **422** `Site closed on {date}: {reason}` si el día local del slot está en `yms.site_closure`. `CreateConfirmedAppointment` acepta la rampa como `suggested_dock_id`.

### Scope de cliente

Si `user_type == client`: se resuelve `yms.client` por `client_shortname`. Si no hay fila → **403** `yms_client_not_configured`. Se fuerza su `client_id`. Agenda/KPI/detalle solo propios; `over_time_count` solo cuenta citas propias en over time (el cálculo de estado de muelles sigue usando todas las citas vivas, pero el cliente no recibe muelles); `suggested_dock_id`, `dock_id` y códigos de muelle en null; slots sin lista de muelles; sin `ListDocks` ni `CreateConfirmedAppointment`.

En el detalle, el historial también se limpia: `status_history` sin `actor_ref` ni `comment` (se conservan acción, estados, `reason_code`, `occurred_at`, `actor_kind`, `is_revert`); `schedule_history` sin `previous_suggested_dock_id`, `actor_ref` ni `comment`.

### Acción → feature (`allowed_actions`)

Exige `can_write` (o `full_access`). Solo lectura no basta.

| Acción | Feature |
|---|---|
| confirm, reject | `approve_reject` |
| modify | `modify` |
| reschedule | `reschedule` |
| cancel | `cancel` |
| mark_no_show | `mark_no_show` |
| check_in | `check_in` |
| dock_in | `dock_in` |
| complete | `complete` |
| revert | `revert_status` (+ `can_revert`) |

### Errores HTTP

| Código | Casos |
|---|---|
| 422 | `InvalidSlot`, `OutsideOperatingWindow`, `SiteClosed`, `NonexistentLocalTime`, `InvalidEmail`, `ReasonRequired`, `DirectionNotEnabled`, `ClientRequired`, `InvalidConfig`, `OutOfServiceNoteRequired`, hora sin zona, referencia vacía |
| 409 | `DockNotAvailable`, `InvalidTransition`, `NothingToRevert`, `VersionConflict` / `ConfigVersionConflict` (mensaje fijo de reload), `ActiveAppointmentsConflict` (números), `ClosureAlreadyExists`, `DockCodeExists`, duplicate `source_ref` |
| 404 | `AppointmentNotFound` (también cita ajena al cliente), `SiteNotFound`, `DockNotFound`, `ClosureNotFound` |
| 403 | sin feature; cliente no configurado; cliente en ruta de personal / settings |
| 503 | faltan relaciones `yms.*` (migraciones 133–135 y 138) |

## 10. Código

| Capa | Ruta |
|---|---|
| Dominio | `qct/modules/yms/domain/` |
| Aplicación | `qct/modules/yms/application/` (commands/, queries/, scope.py, actions.py) |
| Infraestructura | `qct/modules/yms/infrastructure/` (repos y read models sobre UoW) |
| Wiring | `qct/modules/yms/wiring.py` |
| HTTP | `qct/modules/yms/interface/http.py` (prefijo `/yms`) |
| Frontend | `web/src/features/yms/` (agenda, alta, settings) |
| SQL | `133`, `134`, `135` (kind + closures), `136` (seed Miami Fulfillment), `137` (href configure), `138` (config audit) |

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
