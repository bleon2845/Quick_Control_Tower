# Arquitectura objetivo de Quick Control Tower

> **Estado:** vigente desde 2026-11-23.
> **Alcance:** todo el código nuevo sigue este documento. El código existente migra por fases (sección 12).
> **Fuente oficial:** este documento, junto con `AGENTS.md`, es la fuente para cualquier persona o agente.
> `.cursor/rules/` es un resumen local de esta fuente. No se versiona y no la reemplaza.

## 1. Decisión

Quick Control Tower **no usará MVC** como arquitectura principal. Usará un:

> **Monolito modular con arquitectura hexagonal por módulo, separación de lecturas y escrituras (CQRS ligero),
> procesamiento asíncrono con colas y eventos confiables (Outbox).**

En términos simples: **una sola aplicación y un solo repositorio, dividida en módulos de negocio con fronteras
estrictas**. Cada módulo protege sus reglas, sus datos y sus integraciones. Si un módulo necesita escalar, se ejecuta
en su propio contenedor o servidor sin reescribirlo.

### Por qué no MVC

MVC organiza una pantalla: modelo, vista y controlador. No resuelve lo que este proyecto necesita: varios dominios,
ETL, agentes de IA, integraciones externas, colas y procesos que no tienen pantalla.

| Concepto MVC | Dónde queda aquí |
|---|---|
| View | Next.js (`web/src/features/*`) |
| Controller | Router FastAPI, job, webhook o comando (`interface/`) |
| Model | Se divide en dominio, casos de uso, repositorios y adaptadores |

### Alternativas descartadas

| Opción | Motivo |
|---|---|
| MVC por capas globales | Mezcla dominios y crea archivos gigantes con el tiempo |
| Microservicios ahora | Exige un equipo de plataforma que no existe; multiplica despliegues, redes y fallos |
| Reescritura completa | Riesgo alto para la operación diaria y sin valor durante meses |
| Celery, Alembic, ORM completo | Decisiones vigentes del repo: worker propio, SQL numerado y SQL explícito |

### Cuándo extraer un microservicio

Solo si se cumplen **al menos dos** condiciones, documentadas en un ADR (sección 15):

1. Necesita escalar de forma distinta y un worker separado ya no alcanza.
2. Un equipo distinto lo despliega con otro ritmo.
3. Exige aislamiento regulatorio o de seguridad.
4. Sus fallos no se pueden contener dentro del monolito.

## 2. Diagnóstico del estado actual

Medido en el repositorio el 2026-11-23.

**Lo que ya está bien y se conserva**

- Routers delgados: de 17, solo `auth.py` coincide con una búsqueda de SQL directo.
- API, scheduler y worker ya corren como procesos separados.
- `require_page_access` y `require_feature` ya resuelven permisos.
- 125 archivos de prueba.
- Logs de ejecución de ETL y patrón de módulo en `services/automations/`.

**Lo que limita la escala**

| Hallazgo | Medición | Riesgo |
|---|---|---|
| `services/` plano y mezclado | 195 archivos, 58.473 líneas | Difícil saber quién es dueño de qué |
| SQL repartido | 111 archivos de `services/` con SQL | Un cambio de tabla afecta sitios desconocidos |
| Dependencia invertida | 6 ETL importan `api.app.services.*` | El ETL queda atado a la API |
| Conexiones sin control central | 7 `create_engine` fuera de `services/database.py` | Se puede agotar la base de datos |
| DDL en ejecución | 6 archivos, incluido el arranque de la API | Bloqueos y esquema impredecible |
| Migraciones sin registro | 114 SQL, 10 números repetidos, sin tabla de control | No se sabe qué se aplicó en cada ambiente |
| Todo en esquema `public` | ~90 tablas por prefijo | Sin permisos ni fronteras por dominio |
| Cola no confiable | `BLPOP` sin confirmación ni reintento | Un worker caído pierde el trabajo en curso |
| Archivos gigantes | `PublicQuotePage.tsx` 3.340, `api.ts` 1.962, `public_freight_quotes.py` 1.611 líneas | Cambios riesgosos |
| SQL con f-strings | 21 usos de `text(f"...")` | Revisar cada uno; solo se aceptan identificadores constantes |
| Sin CI | No hay pipeline | Las reglas dependen de la disciplina manual |

## 3. Vista general

```mermaid
flowchart LR
    U[Usuarios] --> N[nginx]
    C[Clientes: correo, WhatsApp, web] --> N
    N --> W[Next.js]
    N --> A[API FastAPI]
    W --> A
    A --> M[Módulos de negocio]
    SCH[Scheduler: solo programa] --> Q[(Colas)]
    A --> Q
    WH[Webhooks] --> Q
    Q --> WE[worker-etl]
    Q --> WF[worker-default]
    Q --> WA[worker-agents]
    WE --> M
    WF --> M
    WA --> M
    M --> PG[(PostgreSQL)]
    M --> R[(Redis: caché)]
    M --> EXT[Mintsoft, Bigin, QuickBooks, Primus, Claude, Graph]
```

Todos los procesos usan **el mismo código**. Cambia el punto de entrada y las colas que atiende cada uno.

## 4. Estructura del repositorio

El código nuevo vive en el paquete `qct/`. `api/` y `services/` se mantienen hasta terminar su migración.

```text
Quick_Control_Tower/
├── qct/
│   ├── core/                     # Técnico y sin negocio
│   │   ├── config.py
│   │   ├── db/                   # engine, SqlUnitOfWork, sesiones de lectura
│   │   ├── queue/                # puerto JobQueue e implementación Redis
│   │   ├── events/               # outbox, despachador, idempotencia
│   │   ├── cache/
│   │   ├── http/                 # cliente con reintentos y circuit breaker
│   │   ├── ai/                   # cliente LLM, costo, validación de salida
│   │   ├── observability/        # logs, trazas, métricas
│   │   ├── security/
│   │   └── errors.py
│   ├── shared/                   # Tipos neutrales y el Protocol UnitOfWork (ports.py)
│   ├── modules/
│   │   └── <modulo>/
│   │       ├── __init__.py
│   │       ├── api.py            # ÚNICA puerta pública del módulo
│   │       ├── domain/           # entidades, value objects, reglas, eventos, errores
│   │       ├── application/
│   │       │   ├── commands/     # casos de uso que escriben
│   │       │   ├── queries/      # casos de uso que leen
│   │       │   ├── ports.py      # interfaces (Protocol)
│   │       │   └── dto.py
│   │       ├── infrastructure/
│   │       │   ├── repositories/ # escritura
│   │       │   ├── read_models/  # SQL de lectura y reportes
│   │       │   └── gateways/     # adaptadores externos
│   │       ├── interface/
│   │       │   ├── http.py       # router FastAPI
│   │       │   ├── schemas.py    # request/response Pydantic
│   │       │   ├── jobs.py       # manejadores de cola
│   │       │   └── events.py     # suscriptores de eventos
│   │       ├── prompts/          # solo si usa IA (.md)
│   │       └── wiring.py         # une puertos con implementaciones
│   ├── pipelines/                # ETL por fuente: extract, transform, load
│   └── entrypoints/
│       ├── api.py
│       ├── worker.py
│       └── scheduler.py
├── api/                          # Legado en migración
├── services/                     # Legado en migración
├── web/                          # Next.js
├── scripts/                      # Migraciones SQL numeradas y utilidades
├── tests/
│   ├── unit/<modulo>/
│   ├── integration/<modulo>/
│   └── architecture/
└── docs/
    └── architecture/
        ├── target-architecture.md
        └── adr/
```

### Módulos de negocio

| Módulo | Responsabilidad | Código actual principal |
|---|---|---|
| `identity` | Usuarios, sesiones, roles, permisos | `app_auth_store`, routers `auth`, `admin_users` |
| `quotes` | Solicitud, tarifas de transporte, cotización y ciclo de vida | `public_freight_quotes`, `freight_quote_*` |
| `transport` | Operación y análisis de Primus, QuickApp | `brokerage_*`, `api/app/services/brokerage` |
| `warehouse` | Inbound, outbound, storage, KPI | `kpi_*`, `operational_overview*`, `asn_*`, `out_*` |
| `commercial` | CRM, BDM, metas | `commercial_*`, Bigin |
| `finance` | P&L, facturación, tarifas de facturación y clientes | `finance_*`, `api/app/services/finance` |
| `rates` | Tarifas de paquetería | `easypost_*` |
| `automations` | Registro, ejecuciones, revisión humana y agentes | `services/automations/` |

Un módulo nuevo requiere un ADR. Si la funcionalidad encaja en uno existente, va allí.

## 5. Reglas de dependencias

Estas reglas son la base de la arquitectura.

```mermaid
flowchart TB
    I[interface] --> APP[application]
    INF[infrastructure] --> APP
    APP --> D[domain]
    W[wiring] --> INF
    W --> APP
```

| Capa | Puede importar | Nunca importa |
|---|---|---|
| `domain` | stdlib, `qct.shared` | FastAPI, SQLAlchemy, pandas, Redis, requests, Anthropic |
| `application` | `domain`, `ports` del módulo, `qct.shared` (el Protocol `UnitOfWork` vive en `qct/shared/ports.py`) y el `api.py` de otros módulos | FastAPI, SQL, clientes externos y `qct.core` |
| `infrastructure` | `application`, `domain`, `qct.core` | `interface`, internos de otro módulo |
| `interface` | `application`, `qct.core`, FastAPI, Pydantic. `interface/http.py` puede importar únicamente `api.app.dependencies` hasta migrar `identity` | SQL, gateways directos y cualquier otro módulo de `api` |
| `wiring.py` | Todas las capas de su módulo | Internos de otro módulo |
| `qct.core` | stdlib y librerías técnicas | `qct.modules`, `api`, `services` |
| `qct.shared` | stdlib | Todo lo demás |

`application` depende del Protocol `UnitOfWork` definido en `qct/shared/ports.py`, sin SQLAlchemy. La implementación `SqlUnitOfWork` vive en `qct/core/db/unit_of_work.py` y solo la usa `infrastructure`.

Reglas entre módulos:

1. Un módulo solo usa otro por su `api.py`. Los contratos de los eventos que emite se publican en ese mismo `api.py`.
2. Un módulo **no consulta ni escribe tablas de otro módulo** en sus escrituras.
3. Los reportes pueden cruzar datos únicamente mediante vistas del esquema `analytics`.
4. No se permiten dependencias circulares. Si aparecen, se usa un evento.
5. El código en `qct/` no importa `api.*`, salvo `interface/http.py`, que puede importar únicamente
   `api.app.dependencies` hasta migrar `identity`. Para usar legado de `services.*`, lo hace solo desde
   `infrastructure/` mediante un adaptador marcado `# legacy-adapter`.

## 6. Patrones de diseño obligatorios

| Patrón | Dónde | Para qué |
|---|---|---|
| **Modular Monolith** | `qct/modules` | Fronteras sin costo de microservicios |
| **Hexagonal / Ports & Adapters** | Cada módulo | Cambiar proveedor sin tocar reglas |
| **Use Case (Command / Query)** | `application/` | Una clase o función por acción de negocio |
| **Repository** | `infrastructure/repositories` | Aislar el SQL de escritura |
| **Unit of Work** | Protocol `UnitOfWork` en `qct/shared/ports.py`, sin SQLAlchemy. Implementación `SqlUnitOfWork` en `qct/core/db/unit_of_work.py` | Una transacción por caso de uso |
| **Read Model** | `infrastructure/read_models` | Consultas y dashboards optimizados |
| **Facade** | `api.py` | Contrato público del módulo |
| **Gateway + Anti-Corruption Layer** | `infrastructure/gateways` | Traducir datos externos a lenguaje propio |
| **Transactional Outbox** | `qct.core.events` | No perder eventos |
| **Idempotent Consumer** | Jobs y eventos | Reprocesar sin duplicar |
| **State Machine** | Dominio | Estados explícitos de cotizaciones y casos |
| **Strategy** | Dominio o aplicación | Reglas de precio, canales y modelos de IA |
| **Retry + Circuit Breaker** | `qct.core.http` | Contener fallas externas |
| **Composition Root** | `wiring.py` | Inyección de dependencias sin framework |

**No usar sin un ADR:** Event Sourcing, CQRS con base separada, microservicios, GraphQL, frameworks de agentes,
contenedores de inyección, ORM declarativo.

## 7. Ejemplo de referencia

Crear una cotización local. Cursor debe copiar esta forma.

**`domain/quote.py`: reglas puras**

```python
from dataclasses import dataclass
from decimal import Decimal

from qct.modules.quotes.domain.errors import InvalidLane


@dataclass(frozen=True, slots=True)
class LocalQuote:
    origin_state: str
    destination_state: str
    sale_amount: Decimal

    def __post_init__(self) -> None:
        if (self.origin_state, self.destination_state) != ("FL", "FL"):
            raise InvalidLane("Local quotes must stay inside Florida")
```

**`application/ports.py`: lo que el caso de uso necesita**

```python
from typing import Protocol

from qct.modules.quotes.domain.quote import LocalQuote


class QuoteRepository(Protocol):
    def add(self, quote: LocalQuote) -> str: ...
```

**`qct/shared/ports.py`: contrato, sin SQLAlchemy**

```python
from typing import Protocol


class UnitOfWork(Protocol):
    def __enter__(self) -> "UnitOfWork": ...

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None: ...

    def publish(self, event: object) -> None: ...
```

**`application/commands/create_local_quote.py`: el caso de uso**

```python
from dataclasses import dataclass
from decimal import Decimal

from qct.modules.quotes.application.ports import QuoteRepository
from qct.modules.quotes.domain.events import QuoteCreated
from qct.modules.quotes.domain.quote import LocalQuote
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class CreateLocalQuote:
    origin_state: str
    destination_state: str
    sale_amount: Decimal


class CreateLocalQuoteHandler:
    def __init__(self, uow: UnitOfWork, quotes: QuoteRepository) -> None:
        self._uow = uow
        self._quotes = quotes

    def __call__(self, command: CreateLocalQuote) -> str:
        quote = LocalQuote(command.origin_state, command.destination_state, command.sale_amount)
        with self._uow as tx:
            quote_number = self._quotes.add(quote)
            tx.publish(QuoteCreated(quote_number=quote_number))  # Outbox en la misma transacción
        return quote_number
```

**`infrastructure/repositories/quote_repository.py`: único lugar con SQL de escritura**

```python
from sqlalchemy import text

from qct.core.db.unit_of_work import SqlUnitOfWork
from qct.modules.quotes.domain.quote import LocalQuote

_INSERT = text("""
    INSERT INTO quotes.freight_quote (origin_state, destination_state, sale_amount)
    VALUES (:origin_state, :destination_state, :sale_amount)
    RETURNING quote_number
""")


class SqlQuoteRepository:
    def __init__(self, uow: SqlUnitOfWork) -> None:
        self._uow = uow

    def add(self, quote: LocalQuote) -> str:
        row = self._uow.connection.execute(_INSERT, {
            "origin_state": quote.origin_state,
            "destination_state": quote.destination_state,
            "sale_amount": quote.sale_amount,
        }).one()
        return row.quote_number
```

**`interface/http.py`: sin negocio**

```python
from fastapi import APIRouter, Depends, status

from api.app.dependencies import require_page_access  # Hasta migrar identity
from qct.modules.quotes.application.commands.create_local_quote import CreateLocalQuote
from qct.modules.quotes.interface.schemas import CreateLocalQuoteIn, QuoteCreatedOut
from qct.modules.quotes.wiring import create_local_quote_handler

router = APIRouter(prefix="/quotes", tags=["quotes"])


@router.post("/local", response_model=QuoteCreatedOut, status_code=status.HTTP_201_CREATED)
def create_local_quote(
    body: CreateLocalQuoteIn,
    _auth=Depends(require_page_access("quotes", write=True)),
    handler=Depends(create_local_quote_handler),
) -> QuoteCreatedOut:
    number = handler(CreateLocalQuote(**body.model_dump()))
    return QuoteCreatedOut(quote_number=number)
```

Los errores de dominio se convierten en respuestas HTTP en un manejador central. Los routers no traducen errores uno por uno.

## 8. Base de datos

### 8.1 Decisiones

- **Motor:** PostgreSQL como fuente de verdad.
- **Acceso:** SQLAlchemy Core con SQL explícito y parámetros. **No se adopta ORM declarativo.**
- **Migraciones:** scripts SQL numerados en `scripts/`. **No se adopta Alembic.**
- **Redis:** caché y transporte de colas. **Nunca es la fuente de verdad.**
- **pandas:** permitido en ETL y analítica. Prohibido en `domain/` y en escrituras transaccionales de la API.
- **Vectores:** `pgvector` solo cuando un agente lo requiera, mediante ADR.

### 8.2 Organización por esquemas

| Esquema | Contenido | Quién escribe |
|---|---|---|
| `identity`, `quotes`, `transport`, `warehouse`, `commercial`, `finance`, `rates`, `automations` | Datos operativos de cada módulo | Solo su módulo |
| `raw` | Copia fiel de las fuentes, con `source`, `external_id`, `payload`, `ingested_at` | Pipelines |
| `staging` | Datos limpios y normalizados | Pipelines |
| `analytics` | Vistas, marts y snapshots de dashboards | Pipelines y procesos de snapshot |
| `ops` | Migraciones, outbox, jobs, ejecuciones y auditoría | `qct.core` |
| `public` | Legado y vistas de compatibilidad temporales. Las tablas actuales `automation_*` siguen aquí hasta la Fase 3 | No se crean objetos nuevos |

**Flujo de datos:** `Fuente externa → raw → staging → analytics → API → Dashboard`.
Los dashboards nunca leen de `raw`.

### 8.3 Convenciones de diseño

| Tema | Regla |
|---|---|
| Nombres | `snake_case`, tablas en singular, sin prefijo si el esquema ya da contexto |
| Clave primaria | `id BIGINT GENERATED ALWAYS AS IDENTITY` |
| ID público | Número de negocio o `UUID`; no exponer `id` secuencial a clientes |
| Fechas | `TIMESTAMPTZ` en UTC; `DATE` solo para fechas de negocio |
| Dinero | `NUMERIC(14,2)` con `currency CHAR(3)` si puede variar; nunca `FLOAT` |
| Auditoría | `created_at`, `updated_at`; `created_by`, `updated_by` si lo edita una persona |
| Estados | `TEXT` con `CHECK` o tabla catálogo |
| JSONB | Solo para payloads externos o datos realmente variables |
| Integridad | `NOT NULL`, `CHECK`, `UNIQUE` y `FK` dentro del módulo |
| Entre módulos | Referencia por ID sin `FK` |
| Duplicados | `UNIQUE (source, external_id)` en todo dato externo |
| Borrado | Lógico (`deleted_at`) en datos de negocio; físico solo en temporales |
| Índices | Justificados por una consulta real; prefijo `ix_`, únicos `ux_`, FK `fk_`, check `ck_` |
| Datos personales | Marcados en el diccionario, nunca en logs, anonimizados fuera de producción |

### 8.4 Migraciones

1. Una migración por archivo: `scripts/NNN_<modulo>_<descripcion>.sql`. **El siguiente número libre es 131.**
2. Antes de crear una, revisar el último número. No reutilizar números (desde 112 el comando `migrate.py` exige número único).
3. Las migraciones ya aplicadas **no se editan**. Se corrige con una nueva.
4. Deben ser idempotentes y llevar encabezado con propósito, riesgo y reversa.
5. **Prohibido DDL en código de aplicación**, ETL o arranque de contenedores. Lo existente se retira en la Fase 0.
6. Se aplican primero en Dev/Test, luego en producción, con respaldo verificado.
7. El registro vive en `ops.schema_migration` (número, archivo, checksum, fecha y usuario). La clave es `filename` (script 117); el número puede repetirse solo en el legado &lt;112.

**Cambios sin parar la operación (Expand / Contract):**

1. **Expand:** agregar columna o tabla nueva, sin romper lo actual.
2. **Migrate:** el código escribe en ambas y se rellena por lotes.
3. **Switch:** el código lee de la nueva.
4. **Contract:** en un despliegue posterior, eliminar lo anterior.

**En tablas grandes:** usar `SET lock_timeout = '5s'`, `CREATE INDEX CONCURRENTLY` en un archivo sin transacción,
agregar restricciones `NOT VALID` y luego `VALIDATE CONSTRAINT`, y actualizar por lotes.

### 8.5 Mover tablas a su esquema

```sql
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE SCHEMA IF NOT EXISTS quotes;
ALTER TABLE public.public_freight_quotes SET SCHEMA quotes;
ALTER TABLE quotes.public_freight_quotes RENAME TO freight_quote;
CREATE VIEW public.public_freight_quotes AS SELECT * FROM quotes.freight_quote;
COMMIT;
```

La vista mantiene funcionando el código legado de lectura. **Precaución:** `TRUNCATE`, `COPY` y `pandas.to_sql` no
funcionan igual sobre una vista, así que los escritores de esa tabla se migran antes o en el mismo despliegue.
Cada movimiento se prueba primero en Dev/Test.

### 8.6 Transacciones y consistencia

- Una transacción por caso de uso, abierta con el Protocol `UnitOfWork`. `SqlUnitOfWork` es quien ejecuta el SQL.
- **Nunca** llamar a Claude, correo, WhatsApp u otra API dentro de una transacción.
- Efectos externos: guardar estado y evento en la transacción; ejecutarlos después desde un worker.
- Todo job y evento debe poder ejecutarse dos veces sin duplicar resultados.
- `UPSERT` con clave natural para datos de fuentes externas.

### 8.7 Conexiones

Solo `qct.core.db` crea engines nuevos. El punto único es `qct/core/db/engine.py`: inicialización
perezosa, pool por proceso y `sslmode=require` en RDS. Conexiones a fuentes externas también se declaran
allí con nombre propio. El engine legado sigue en `services/database.py` hasta que sus llamadores se
muevan; no se agregan `create_engine` fuera de `qct/core/db`.

| Proceso | `pool_size` | `max_overflow` | `statement_timeout` |
|---|---:|---:|---|
| API, por proceso | 5 | 5 | 30 s |
| worker-default | 2 | 2 | 5 min |
| worker-agents | 3 | 2 | 30 s |
| worker-etl / scheduler | 2 | 1 | 15 min |

Son valores iniciales y se ajustan con mediciones. **La suma de todas las conexiones máximas debe quedar por debajo
del 70 % de `max_connections`.** Al superarlo, se agrega RDS Proxy o PgBouncer.

### 8.8 Usuarios de base de datos

| Rol | Permisos |
|---|---|
| `qct_migrator` | DDL; solo durante migraciones |
| `qct_api` | Lectura y escritura en esquemas operativos, lectura en `analytics` |
| `qct_worker` | Igual que API, más `ops` |
| `qct_etl` | Escritura en `raw`, `staging`, `analytics` |
| `qct_agents` | Solo lo necesario para sus casos, sin DDL ni borrado |
| `qct_readonly` | Solo lectura, para análisis y BI |

### 8.9 Rendimiento, crecimiento y continuidad

| Señal | Acción, en este orden |
|---|---|
| Consulta lenta | `EXPLAIN (ANALYZE, BUFFERS)` e índice |
| Dashboard pesado | Snapshot o vista materializada en `analytics` |
| Tabla con más de ~50 M de filas o retención clara | Particionar por fecha |
| Lecturas compiten con escrituras | Réplica de lectura para `analytics` |
| Demasiadas conexiones | RDS Proxy o PgBouncer |

**Respaldos:** recuperación a un punto en el tiempo, retención mínima de 14 días y **una prueba de restauración por
trimestre**. Dev/Test **nunca** se conecta a la base de producción.

## 9. Procesos, colas y agentes

### 9.1 Reglas

- **Scheduler:** solo programa y encola. No procesa, no carga pandas y no llama a IA.
- **API:** responde rápido. Si algo tarda más de ~2 segundos, encola un job.
- **Workers:** ejecutan el trabajo, separados por tipo de carga.

| Cola | Worker | Carga |
|---|---|---|
| `critical` | worker-default | Acciones del usuario y aprobaciones |
| `default` | worker-default | Cargas de archivos y correos |
| `analytics` | worker-default | Cálculos y snapshots |
| `etl` | worker-etl | Sincronización de fuentes |
| `agents` | worker-agents | IA y atención de solicitudes |
| `*.dead` | Ninguno | Trabajos fallidos para revisión humana |

### 9.2 Contrato de todo job

Cada job debe tener: `job_id`, `kind`, `version`, `idempotency_key`, `correlation_id`, payload validado, tiempo máximo,
número máximo de reintentos con backoff, y destino de fallidos.

**Procesamiento confiable:** tomar con `BLMOVE` hacia una lista de procesamiento, confirmar al terminar y devolver a la
cola los trabajos abandonados. El estado durable vive en `ops.job`. El código depende del puerto `JobQueue`, por lo que
luego se puede cambiar Redis por SQS sin tocar los módulos.

### 9.3 Agentes de IA

Cada agente es un flujo controlado por código, no un modelo decidiendo libremente:

```text
Entrada → Deduplicar → Clasificar (IA) → Extraer (IA) → Validar (código) → Calcular (código)
→ Redactar (IA) → Revisión humana → Ejecutar efecto externo → Registrar
```

Reglas (además de `docs/modules/Automations.md`):

1. La IA interpreta, extrae, clasifica y redacta. **El código calcula y decide.**
2. Salidas en JSON validado con Pydantic y nivel de confianza.
3. Todo contenido externo es no confiable; el modelo no recibe herramientas para escribir o enviar.
4. Los prompts viven en `.md`, versionados.
5. El proveedor y el modelo se configuran por tarea detrás de `qct.core.ai`.
6. Se registran tokens, costo, modelo, versión del prompt, duración y resultado.
7. Presupuesto máximo por caso y por día.
8. Cada agente tiene casos de evaluación con datos anonimizados antes de pasar a producción.

Hasta la Fase 2, cada agente vive en `services/automations/<nombre>/` con las capas `domain`, `application`,
`infrastructure` e `interface`. Su HTTP solo delega: traduce la entrada, llama un caso de uso y da forma a la
salida. El panel nuevo llama desde `web/src/features/automations/api/`. La tabla de stack de
`docs/modules/Automations.md` describe el estado actual del repositorio, no el destino de ese código.

## 10. Frontend (Next.js)

```text
web/src/
├── app/                # Rutas: solo composición, sin lógica
├── features/
│   └── <modulo>/
│       ├── index.ts    # Exportación pública
│       ├── api/        # llamadas HTTP del módulo
│       ├── hooks/      # React Query
│       ├── components/
│       ├── model/      # tipos, esquemas, formateadores, reglas de UI
│       └── query-keys.ts
├── shared/
│   ├── ui/             # componentes sin negocio
│   ├── api/            # cliente HTTP base (proxy /qct-api)
│   ├── hooks/
│   └── lib/
└── i18n/
```

- `app/` importa `features/`; `features/` importa `shared/`; `shared/` no importa `features/`.
- Una feature usa otra solo mediante su `index.ts`.
- Solo el proxy `/qct-api` y el cliente base hablan con el backend. Los componentes no usan `fetch`.
- Estado del servidor en React Query. Estado de UI local en React.
- **El frontend no calcula valores de negocio**: los recibe de la API.
- Textos en `i18n/translations.ts`.
- En páginas Ledger (`[data-theme="ledger"]`), `.text-white` se remapea a tinta (`#1C1B19`). Un botón oscuro con `text-white` queda negro sobre negro y el rótulo no se lee.
  - Acción primaria: `btn-primary` (fondo tinta, texto crema `#F4F1E8`).
  - Acción secundaria: `btn-secondary`.
  - Prohibido `bg-ledger-ink` + `text-white` y `bg-quick-black` + `text-white` en páginas Ledger.
- Los `h1` y los títulos de modal van en Title Case (inicial de cada palabra): `Customer Catalog`, `New Customer`, `Edit Customer`. Los kickers siguen en MAYÚSCULAS. Los subtítulos siguen en sentence case.
- Todo componente contempla estados de carga, vacío y error.
- Límite orientativo: 300 líneas por componente y 150 por hook. `web/src/lib/api.ts` no crece: los endpoints nuevos van
  en `features/<modulo>/api/`.

## 11. Infraestructura

### 11.1 Ambientes

| Servidor | Función | Datos |
|---|---|---|
| **Control Tower** (ya existe) | Operación diaria | Producción |
| **Dev / Test** | Probar antes de producción | Datos de ejemplo o anonimizados; correo a Mailpit |
| **Agentes** | Atender solicitudes | Producción, con rol restringido |

Dev/Test debe ser igual a producción en versiones. Todo cambio pasa: **Local → Dev/Test → Producción**.

### 11.2 Etapas de crecimiento

| Etapa | Infraestructura | Señal para avanzar |
|---|---|---|
| **1. Ahora** | Servidor actual + `worker-agents` (512 MB, 0,5 CPU) + Dev/Test | Un agente atiende clientes reales |
| **2. Crecimiento** | Servidor de Agentes (2 vCPU, 4 GB, 50 GB) | RAM mayor a 70 % sostenida o colas con espera creciente |
| **3. Escala** | ECS Fargate + SQS + ALB, base con réplica y proxy | Picos irregulares o varios agentes con alto volumen |

### 11.3 Estándares de operación

- Imágenes Docker versionadas por commit; se despliega la misma imagen en todos los ambientes.
- Variables por ambiente. Secretos fuera del repositorio.
- Endpoints `/health` (vivo) y `/ready` (dependencias listas).
- Logs JSON con `correlation_id`, módulo y duración, sin datos personales.
- Alertas mínimas: API caída, cola creciente, jobs fallidos, ETL atrasado, memoria, conexiones y costo de IA.
- Rollback definido antes de cada despliegue.
- Webhooks con firma validada, límite de tasa y deduplicación.

## 12. Plan de migración

Se usa el patrón **Strangler Fig**: lo nuevo reemplaza gradualmente lo viejo, sin detener la operación.

**Regla diaria**

| Tipo de trabajo | Qué hacer |
|---|---|
| Funcionalidad nueva | En `qct/` y `web/src/features/` |
| Corrección pequeña en legado | Se corrige donde está, sin mezclar refactor |
| Cambio grande en legado | Primero se migra ese caso de uso |
| Migración | PR separado, **sin cambios de comportamiento**, con pruebas antes y después |

**Fases**

| Fase | Contenido | Criterio de salida |
|---|---|---|
| **0. Barandas** | Protección para que las pruebas no salgan de un host local; paquete `qct/`; `qct.core.db` único; `ops.schema_migration`; inventario de migraciones; CI; prueba de fronteras; retirar DDL del arranque. El avance y lo pendiente están debajo. Los `create_engine` nuevos solo van en `qct/core/db` | CI bloquea violaciones, las pruebas no alcanzan un host remoto y un solo punto crea engines |
| **1. Módulo piloto: `quotes`** | Migrar `public_freight_quotes` por casos de uso y frontend de cotización | Mismos resultados, mismas rutas, pruebas verdes |
| **2. Cola confiable y agentes** | `JobQueue`, `ops.job`, outbox, cola de fallidos, `worker-agents`, primer agente | Un worker caído no pierde trabajos |
| **3. Datos** | Esquemas, roles y mover tablas por módulo | Cada módulo escribe solo en su esquema |
| **4. Módulos de lectura** | `rates`, `warehouse`, `transport`, `commercial` | Sin imports `services → api` |
| **5. `finance`** | Último por su criticidad, con comparación contra resultados actuales | Cifras idénticas |
| **6. `identity` y cierre** | Autenticación y retiro de `api/app/services` y `services/` | Legado eliminado |
| **7. Escala** | Servidor de Agentes y ECS cuando las señales lo pidan | Capacidad según demanda |

**Fase 0, avance**

Hecho:

- Las pruebas no usan el `DATABASE_URL` de `.env`. PostgreSQL queda bloqueado y un host que no sea `localhost`, `127.0.0.1` o `db` detiene la ejecución.
- Existe el paquete `qct/` con el Protocol `UnitOfWork`, `SqlUnitOfWork`, errores base, configuración y el único engine nuevo.
- `publish()` lanza `UnitOfWorkError` hasta que exista el Outbox. No guarda el evento ni lo da por enviado. Entrar dos veces a la misma unidad cierra la conexión abierta y falla.
- `scripts/112_ops_schema_migration.sql` crea `ops.schema_migration`. Está escrito y no está aplicado.
- `scripts/migrate.py` funciona con `python scripts/migrate.py` y con `python -m scripts.migrate`. Muestra el estado. Aplicar exige `--apply` y `--confirm-host` igual al host real. No ejecuta los scripts anteriores a 112.
- El perfil `migrator` no define `statement_timeout` y usa `lock_timeout` de 5 segundos. Cada migración y su fila van en su propia transacción. Si una falla, las anteriores quedan aplicadas.
- La marca `-- qct:no-transaction` ejecuta una sola sentencia fuera de transacción y registra la fila después. Sirve para `CREATE INDEX CONCURRENTLY`.
- Si `ops.schema_migration` no existe, el estado lo dice y aplicar puede crear la tabla. Cualquier otro error de lectura detiene el comando sin aplicar nada.
- Un checksum distinto en una migración ya registrada detiene `--status` y `--apply`. El SQL se envía con `%` escapado, para que no se lea como parámetro.
- `pytest tests/architecture` vigila las fronteras. `qct/` no agrega excepciones.
- CI (GitHub y Gitea) ejecuta unitarias sin base y un job `integration` con PostgreSQL 16 de servicio. Sin secrets, sin `.env` y sin RDS.
- Prueba `integration` de `scripts/112_ops_schema_migration.sql` (dos veces) y de `LIKE '%x%'` vía `migrate.execute_literal`, con `compose.test.yml` / `scripts/test-db.ps1` en local.
- Inventario de DDL runtime: `docs/architecture/runtime-ddl-inventory.md`. Migraciones **117–122** (y **123** DROP tablas Mintsoft sin uso).
- `migrate.py --baseline` / `--check` / `--apply` (con log por archivo). `--check` ignora las 4 `mv_*` retiradas (045) y no marca `public` como sobrante.
- **B2 ronda 1 (Warehouse):** `ensure_*` Mintsoft/OO/KPI/location sustituidos por `qct.core.db.schema_guard.require_relations`.
- **Capas ASN (piloto):** scripts **124–126** (`raw` / `staging.mintsoft_asn_line` / `analytics.asn_line` + vistas `public.*`). Inventario: `docs/architecture/warehouse-layers-asn.md`.
- **Capas Orders (ronda 2):** scripts **127–128** (`raw.mintsoft_order` / `staging.mintsoft_order_line` + `mintsoft_order_namevalue` / `analytics.order_line` + vistas `public.*`). Inventario: `docs/architecture/warehouse-layers-orders.md`.
- **Capas Overview (ronda 3):** script **129** (`analytics.overview_order_line` + `analytics.overview_snapshot_*` + vistas `public.*`). Sin raw propio. Inventario: `docs/architecture/warehouse-layers-overview.md`.
- **Capas KPI (ronda 4):** script **130** (`analytics.*_monthly_*` + `warehouse.in_full_issue` / `in_full_order` / `on_time_issue` / `outbound_ontime_override` + vistas `public.*`). Inventario: `docs/architecture/warehouse-layers-kpi.md`.
- **Capas Storage (ronda 5):** scripts **131–132** (`raw.mintsoft_location` / `warehouse.location` / `analytics.storage_location_snapshot` + vistas `public.*`). Sin raw del ProductsInLocationReport. Inventario: `docs/architecture/warehouse-layers-storage.md`.
- **Capas Transport Brokerage:** script **143** (`raw.primus_api_extract` / `staging.primus_shipment|primus_quote|quickapp_quote` / `analytics.shipment|shipment_open|shipment_closed` / `transport.sync_meta` + vistas `public.*`). Inventario: `docs/architecture/transport-layers.md`.
- Guía IT: `docs/operations/migraciones-produccion.md`.

Pendiente:

- **A2 — esquema real de producción:** IT exporta solo la estructura de RDS (sin datos) a una base local de revisión. Aún no hay volcado ni carga automática en las pruebas.
- **B2 rondas siguientes:** Finance, Commercial, Quotes, Auth, Transport, EasyPost, dashboard snapshot, `ensure_etl_log`.
- Roles `qct_migrator`, `qct_api` y `qct_worker`.
- Mover el engine legado de `services/database.py` cuando sus llamadores pasen a `qct`.

**Alta histórica**

La base ya tiene el esquema de los scripts 001 a 111. Esos archivos no se vuelven a ejecutar.
Con 112 y 117 aplicadas:

```bash
python scripts/migrate.py --baseline --confirm-host <host>
```

Inserta una fila por archivo &lt;112 (checksum, `applied_by=baseline`) sin correr el SQL. Segunda ejecución no duplica. Checksum distinto detiene el comando.

**Cómo migrar un caso de uso**

1. Escribir pruebas que fijen el comportamiento actual.
2. Crear dominio, puerto, caso de uso y repositorio en `qct/`.
3. Hacer que el código viejo delegue al nuevo, conservando su firma.
4. Comparar resultados con datos reales de lectura o en Dev/Test.
5. Cambiar el router.
6. Eliminar el código viejo cuando no tenga referencias.

## 13. Pruebas

| Nivel | Qué prueba | Base de datos |
|---|---|---|
| Unitarias | Dominio y casos de uso con puertos falsos | No |
| Integración | Repositorios, read models y gateways | PostgreSQL de prueba |
| Contrato | Respuestas de API y clientes externos simulados | Según caso |
| Arquitectura | Reglas de la sección 5 | No |
| Evaluaciones de IA | Exactitud por campo con casos anonimizados | No |
| E2E | Flujos críticos | Dev/Test |

Las reglas de precios, cálculos y estados exigen pruebas unitarias con casos límite.

## 14. Definición de terminado

Un cambio termina cuando:

- [ ] Está en el módulo y la capa correctos.
- [ ] No viola las reglas de dependencias.
- [ ] Tiene pruebas, y `pytest` pasa.
- [ ] Si toca `web/`: `npm run lint` y `npm run build` pasan.
- [ ] Si toca datos: migración numerada, idempotente y con plan de reversa.
- [ ] Si tiene efecto externo: idempotencia, reintentos y registro.
- [ ] No expone secretos ni datos personales en logs.
- [ ] Documentación del módulo actualizada.

## 15. Decisiones de arquitectura (ADR)

Toda excepción o cambio a este documento se registra en `docs/architecture/adr/NNNN-titulo.md` con: contexto, decisión,
alternativas, consecuencias y fecha. Sin ADR, el documento prevalece.

**Prioridad cuando hay conflicto:** instrucción explícita de la tarea → ADR → este documento → guías de módulo → estilo
del código existente.
