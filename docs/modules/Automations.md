# Automatizaciones con IA — reglas de trabajo

> **Estado:** en diseño. Este documento define contexto, stack, arquitectura y reglas para la capa de
> automatizaciones con IA. Todo agente (Cursor, Claude Code u otro) debe leerlo y seguirlo antes de
> tocar `services/automations/`, sus routers en `api/app/routers/` o su sección del panel en `web/`.

## Objetivo

Agregar a **Quick Control Tower** una capa de automatizaciones con IA para la operación de transporte y
logística. No es un proyecto aparte: todo se construye dentro de este monorepo, respetando las
convenciones de [`AGENTS.md`](../../AGENTS.md).

Ejemplos de automatizaciones previstas (se construyen solo cuando se pidan, una por tarea):

- Leer correos con asuntos específicos, analizar sus PDFs adjuntos, extraer datos y categorizarlos para
  facturar el transporte.
- Chatbot que recibe solicitudes de cotización y responde con base en tarifas definidas.
- Envío de mensajes operativos (prioridades, pedidos, asignaciones) al equipo, conductores o clientes.
- Otras que se definirán más adelante.

## Stack (el actual del repo — respetarlo)

| Necesidad | Qué usar | Dónde |
|-----------|----------|-------|
| Lenguaje backend | Python 3.11 (versión de las imágenes Docker) | `Dockerfile`, `api/Dockerfile` |
| API | FastAPI | `api/app/` (importa `services.*` vía `sys.path` en `api/app/main.py`) |
| Lógica compartida | Módulos Python | `services/` |
| Base de datos | PostgreSQL + SQLAlchemy 2 | `services/database.py` |
| Migraciones | Scripts SQL numerados, aplicados manualmente (**no hay Alembic**) | `scripts/NNN_*.sql` (siguiente libre: revisar el último número) |
| Validación / esquemas | Pydantic v2, pydantic-settings | `api/app/schemas/` |
| Tareas programadas | APScheduler (hora local del servidor) | contenedor `scheduler`, `services/etl/scheduler/scheduler.py` |
| Tareas en segundo plano | Worker propio con cola en Redis (**no hay Celery**) | contenedor `worker`, `api/app/jobs/` |
| Caché / colas | Redis | `REDIS_URL` |
| HTTP a servicios externos | `requests` | patrón de `services/api/base_api.py` |
| Correo saliente | SMTP (Mailpit en desarrollo) | `.env.example` |
| Registro de ejecuciones | Patrón existente de logs de sync | `services/etl/sync_run_log.py`, página de estado ETL |
| Panel de administración | Next.js 15 + React 19 + TypeScript + Tailwind + React Query + ECharts | `web/`, rutas en `web/src/app/platform/` |
| Textos de UI | i18n | `web/src/i18n/translations.ts` |
| Cliente HTTP del panel | Proxy `/qct-api` | `web/src/lib/api.ts` |
| Autenticación | JWT existente (admin de empresa, admin de usuarios) | `api/app/dependencies.py`, `services/app_auth_store.py` |
| Pruebas | pytest (sin conftest, fixtures inline) | `tests/` |
| Calidad frontend | `npm run lint`, `npm run build` | `web/` |
| Infraestructura | Docker Compose + `.env` | `compose.yml`, `compose.dev.yml`, `services/secrets_env.py` |

Los permisos nuevos (por ejemplo facturación u operación) **amplían** el modelo de auth existente; no se
crea un sistema de roles paralelo.

### Dependencias nuevas aprobadas

Agregarlas a `requirements.txt` **y** `api/requirements.txt` (versión fijada) solo cuando la tarea las
necesite:

- `anthropic` — API de Claude. Modelo configurable con la variable `ANTHROPIC_MODEL`; clave en
  `ANTHROPIC_API_KEY`. Salidas estructuradas en JSON validadas con Pydantic.
- `pdfplumber` — texto y tablas de PDFs. Si el PDF es escaneado, se envían las páginas como imagen al
  modelo.

Cualquier otra librería (SDK de Microsoft Graph, Gmail, WhatsApp, Slack, etc.) requiere preguntar antes y
explicar por qué `requests` no es suficiente.

### Decisiones pendientes (preguntar cuando una tarea las necesite)

- Correo entrante: Microsoft Graph, Gmail API o IMAP.
- Mensajería: WhatsApp Cloud API; Slack o Teams como canal secundario.
- Facturación: exportación Excel/CSV, QuickBooks Online (ya integrado para P&L) u otro sistema.

## Arquitectura

- **Un módulo por automatización** en `services/automations/<nombre>/`, con su disparador (correo,
  mensaje, horario o webhook), sus pasos, sus prompts y su salida.
- **Disparadores:**
  - Por horario → jobs registrados en el scheduler existente.
  - Trabajo pesado o bajo demanda → tareas en el worker Redis existente.
  - Webhooks → routers nuevos en `api/app/routers/`.
- **Nunca** se ejecuta una automatización dentro del proceso de la API en producción; solo en
  `scheduler` o `worker`.
- **Registro central** (tabla en PostgreSQL): cada automatización se activa, desactiva y configura desde
  una sección nueva del panel en `web/`.
- **Registro de ejecuciones:** estado, entrada, salida, errores, duración y costo estimado de IA
  (tokens), siguiendo el patrón de `services/etl/sync_run_log.py`.
- **Prompts** en archivos `.md` dentro de cada módulo; nunca incrustados en el código.
- **Reglas de negocio configurables** (patrones de asunto, categorías, tarifas, prioridades, plantillas de
  mensajes) en base de datos, editables desde el panel.
- **Integraciones externas** (correo, mensajería, facturación) detrás de interfaces propias, para cambiar
  de proveedor sin tocar las automatizaciones.

## Reglas de negocio y seguridad

- La IA **interpreta, extrae y clasifica**. Los cálculos (precios, totales, prioridades) los hace siempre
  el código con reglas definidas, nunca el modelo.
- Toda decisión de la IA lleva un **nivel de confianza**. Si es bajo o faltan datos, el caso va a una
  **cola de revisión humana** en lugar de ejecutarse.
- Nada con efecto externo irreversible (emitir facturas, enviar mensajes masivos, responder a clientes con
  precios fuera de tarifa) se hace **sin aprobación humana**, salvo autorización explícita para ese caso.
- Credenciales solo en variables de entorno / `.env`, documentadas en `.env.example`. Nada de datos
  sensibles en logs.
- Reintentos con backoff y manejo de errores en todas las llamadas externas.
- Detección de duplicados en documentos y mensajes procesados (hash o ID externo con restricción única en
  BD).

## Forma de trabajo

- Trabajar solo en la tarea pedida en cada mensaje, sin adelantarse a otras.
- Antes de una tarea grande, proponer un plan corto y esperar aprobación.
- Si algo no está claro, preguntar antes de suponer.
- Reutilizar lo que ya existe en el repo antes de crear algo nuevo.
- Al terminar cada tarea: resumir qué cambió, cómo probarlo (incluidos los scripts SQL a aplicar) y qué
  queda pendiente.
- Código en inglés; comentarios, documentación y textos de interfaz en español.
- Toda funcionalidad nueva viene con pruebas en pytest.
- Mantener este documento actualizado cuando cambie una decisión (stack, decisiones pendientes,
  arquitectura).

## Hoja de ruta sugerida

1. **Núcleo** (sin integraciones externas): tablas de registro, ejecuciones y cola de revisión; estructura
   base de `services/automations/` (interfaz de módulo, carga de prompts `.md`); cliente Claude con
   validación Pydantic y registro de tokens/costo; página mínima en el panel.
2. **Piloto:** extracción de PDFs para facturación con carga manual desde el panel (sin correo todavía).
3. Conectar el disparador de correo al piloto.
4. Siguientes automatizaciones (cotizaciones, mensajería operativa).
