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

## Stack (estado actual del repositorio)

> Esta tabla describe el sistema que ya corre. No es el destino del código nuevo. Las decisiones de stack
> siguen vigentes: sin Celery, sin Alembic, worker propio y SQL numerado. El código nuevo de agentes sigue
> la sección Arquitectura y [`docs/architecture/target-architecture.md`](../architecture/target-architecture.md).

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

### Decisiones tomadas

- Correo entrante: **Microsoft Graph**, con `requests` (sin SDK). El SMTP actual solo envía correo.
  App de Entra ID "Quick Control Tower" con `Mail.Read` (Application) y consentimiento de admin.
  Variables `MS_GRAPH_*` en `.env`. Cliente: `services/automations/mail/graph_client.py`.
  Prueba manual: `python scripts/test_outlook_connection.py`.
  Búsqueda (`services/automations/mail/inbox.py`): Inbox, asunto contiene `DOCUMENTOS IMPORTACIÓN`
  (sin importar tildes ni mayúsculas) y PDF con `HBL` en el nombre.
  Listado manual: `python scripts/list_outlook_hbl_emails.py --days 30`.
- ASN del asunto (`services/automations/mail/asn.py`): los extrae el código, no la IA. Formas:
  `OI 26000038-26000041`, `OI 26000031 LANDERS - OI 26000032` y la abreviada del PDF `OI-26000041/38`.
  El cruce con Mintsoft queda pendiente.
- Elección del PDF (`container_size/document_selection.py`), **sin IA**: regla 1 por nombre
  (HBL primero, luego BL/B-L/MBL/MULTBL/BOL/BILL OF LADING); regla 2, solo si ningún nombre coincide,
  por el texto del PDF ("BILL OF LADING", prefiriendo HOUSE/HBL). Se toman **todos** los BL de la mejor
  regla: un correo puede traer un BL por cliente (LANDERS / INCAMETAL), cada uno con su ASN. Si nada
  coincide (p. ej. solo un booking `BK ...`), el correo queda sin documento.
- Extracción del BL: tamaño del contenedor (`20`/`40`), puerto, ciudad y país (ISO-2) de origen
  (Port of Loading, o Place of Receipt) y de destino (Port of Discharge, o Place of Delivery), y
  cantidad/tipo de bultos (opcional). Al modelo va el texto con columnas (`layout=True`) y la imagen
  de la primera página. Sin puertos el caso queda en revisión. Columnas: `scripts/103_automation_container_details.sql`.
- Primera extracción del PDF: solo el tamaño del contenedor, `20` o `40`. El modelo clasifica
  (`40HQ` cuenta como `40`). El código acepta el dato si la confianza es al menos 0.80; si no, el caso
  queda en revisión. Ejemplo: `data/MAEU275448374_HBL.pdf`.
  Lectura manual: `python scripts/read_container_size_pdf.py`.
  Tabla: aplicar `scripts/093_automation_container_size.sql`.
- Cliente Claude (paso 1): `services/automations/claude_client.py`. Modelo por `ANTHROPIC_MODEL`
  (si falta, `claude-sonnet-4-6`). Prueba manual: `python scripts/test_claude_connection.py`.
- **Documentos de importación** (`services/automations/import_documents/`): proceso completo por correo.
  Pasos: 1 ASN del asunto → 2 **validación en Mintsoft** (`mintsoft_asn_list`, el ASN es el inicio de
  `po_reference`: `26000038` → `26000038-OI-00011`; si un ASN no existe, el correo se detiene) →
  3 elección de BL (sin IA) → 4 lectura con Claude → 5 asociación ASN↔BL (único BL, OI en nombre, OI en el
  PDF, cliente del asunto en el nombre; si no, revisión) → 6 guardado en una transacción.
  Claude solo se usa después de validar los ASN.
  - Tablas (`scripts/104_automation_import_documents.sql`): `automation_import_mail` (un registro por
    correo: estado, paso fallido, motivo, intentos, tokens) y `automation_import_asn` (**ASN como primera
    columna y clave**; un ASN aceptado no se reemplaza). Vista `v_automation_import_asn` con los datos del BL.
  - Reintentos: solo fallos que pueden resolverse con el tiempo (`asn_validation`, `extraction`, `save`),
    dentro de la ventana `QCT_IMPORT_DOCUMENTS_DAYS` (14). Sin ASN en el asunto o sin BL no se reintenta.
    Las respuestas "RE:" sin PDF se ignoran.
  - Ejecución: scheduler cada 30 min (:10/:40) con `QCT_IMPORT_DOCUMENTS_ENABLED=true`. Manual:
    `python -m services.automations.import_documents [--days 30] [--dry-run]`.
  - Panel: Finances → Settings → Status Automations (`/platform/finances/settings/status-automations`), API
    `GET /api/automations/import-documents/{summary,mails,asns}`. Ahí quedan el estado,
    los tokens y el costo. Si el costo guardado está vacío, se calcula con las tarifas por token.
  - Inbound en Billing (`/platform/finances/billing`): todos los ASN de Mintsoft del mes y del
    cliente filtrado, uno por `asn_id`. El BL se une por el prefijo de `po_reference`. Si hay
    documento, o si el ASN es Return (se liquida solo con Mintsoft), el estado es Invoiced y se
    muestran el número de BL (cuando va en el nombre), el contenedor, el tipo de bulto y la cantidad.
    Si el modelo no leyó las cajas y el texto trae `1283CARTONS`, el código completa esa cantidad.
    Sin documento y sin ser Return, el estado es Pending.
    Si un ASN tiene varias filas en Mintsoft, cajas y contenedor quedan solo en la primera.
    Lines es el conteo de filas del ETL (`asn_item_id`). Qty units es la suma de
    `ITEM_QUANTITYRECEIEVED`. La cantidad del Goods In Type es `QUANTITY` una sola vez: Mintsoft
    la repite en cada línea, así que no se suma (72 en 26 líneas no es 1.872).
    Las cajas del documento van a `Inventory Classification / Unit - Receiving` de Inbound,
    una vez por documento. Los ASN clasificados como Return (la misma regla de la página de Inbound) suman, por ASN y
    según la semana del Booked Date: Pallet en `Pallet In` de Receiving, Carton en
    `Unit In - returns` de Receiving, con esa cantidad del tipo. Las unidades recibidas van a
    `Inventory Classification / Unit - Returns` de Inbound.
    API `GET /api/finance/inbound-asns`.

### Decisiones pendientes (preguntar cuando una tarea las necesite)

- Mensajería: WhatsApp Cloud API; Slack o Teams como canal secundario.
- Facturación: exportación Excel/CSV, QuickBooks Online (ya integrado para P&L) u otro sistema.

## Arquitectura

> Esta capa sigue [`docs/architecture/target-architecture.md`](../architecture/target-architecture.md).
> Hasta la Fase 2, cada agente vive en `services/automations/<nombre>/` con las capas `domain`,
> `application`, `infrastructure` e `interface`.
> Su HTTP solo delega: traduce la entrada, llama un caso de uso y da forma a la salida.
> El panel nuevo llama desde `web/src/features/automations/api/`.
> La tabla de stack de arriba describe el estado actual del repositorio.

- **Un módulo por automatización** en `services/automations/<nombre>/`, con su disparador (correo,
  mensaje, horario o webhook), sus pasos, sus prompts y su salida.
- **Disparadores:**
  - Por horario → el scheduler existente solo lo registra y lo encola.
  - Trabajo pesado o bajo demanda → tareas en el worker Redis existente.
  - Webhooks → router delgado que solo delega. Hasta la Fase 2 puede vivir en `api/app/routers/`.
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
