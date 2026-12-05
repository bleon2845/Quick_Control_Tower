# ADR 0001 — Módulo YMS (Yard & Docks)

- **Fecha:** 2026-12-03
- **Estado:** aceptado

## Contexto

Quick necesita agendar la recepción de vehículos y controlar el uso de los muelles en sus bodegas (Miami Fulfillment y Miami In & Out). Ese flujo es el inicio de la operación de almacén: después viene Receiving. El producto se muestra en la UI como **Yard & Docks**, dentro del menú Warehouse → Operate, pero el dominio tiene máquina de estados propia, historial inmutable, numeración pública estable, permisos por acción, notificaciones, y más adelante Mintsoft, CCTV y un agente de correo.

El catálogo de módulos de `docs/architecture/target-architecture.md` no incluye `yms`. Meter la capacidad dentro de `warehouse` se consideró porque la ruta UI vive bajo `/platform/warehouse/yms` y Receiving consumirá sus eventos.

## Decisión

Se crea un **módulo de negocio nuevo**:

| Pieza | Ubicación |
|---|---|
| Código | `qct/modules/yms/` |
| Esquema PostgreSQL | `yms` |
| Frontend | `web/src/features/yms/` |
| Rutas UI | `/platform/warehouse/yms` (menú Warehouse; la página por defecto de Warehouse no cambia) |

YMS expone su contrato solo por `qct/modules/yms/api.py`. Ningún otro módulo escribe sus tablas. Receiving y demás consumidores usarán ese `api.py` o eventos cuando exista el Outbox.

## Alternativa descartada

**Incluir Appointments dentro de `qct/modules/warehouse/`.**

Se descartó porque:

1. YMS tiene una máquina de estados, bitácoras e identidad (`APT-YY-NNNNN`) propias, distintas del KPI y del Operational Overview.
2. Lo usan Transporte y Warehouse; no es solo un subflujo de inbound KPI.
3. Receiving consumirá eventos de citas; conviene una frontera de módulo clara y un esquema `yms` separado.

## Consecuencias

- Hace falta este ADR: el documento de arquitectura no lista `yms` entre los módulos oficiales.
- Notificaciones por correo, escritura/lectura Mintsoft, CCTV e integración con Receiving **esperan el Outbox** (Fase 2 de la arquitectura). Hasta entonces los casos de uso no llaman `publish()`.
- Los clientes YMS viven en `yms.client` / `yms.client_contact`, no en el catálogo de Finance.
- Las features se registran en el catálogo legado `app_feature_catalog` con `page_key = yms`; no se crea un sistema de roles nuevo.
- Flujo de agenda: solo existe la **solicitud** (`requested`). No hay creación directa de cita confirmada; `confirmed` llega al aprobar (entrega 2). La feature `create_confirmed` queda desactivada.
- Los permisos de acción se separan por feature (`approve`, `reject`, `update_driver`, etc.); para clientes existe una lista blanca limitada y configurable por usuario.
- El seed de sitios y muelles (Miami Fulfillment, Miami In & Out) llega por migraciones numeradas en `scripts/`.

## Referencias

- `docs/modules/YMS.md`
- `docs/architecture/target-architecture.md` §4, §8, §15
