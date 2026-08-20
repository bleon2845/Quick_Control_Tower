# Page UI — títulos, copy, tipografía y alertas

Estándar visual de **chrome de página**: encabezado, filtros, títulos de sección, KPI cards, charts, paneles de tabla (copy), empty/error/loading y alertas.

Al crear **otra página**, citar este documento y reutilizar los componentes (`KpiSectionTitle`, `SectionTitle`, `ChartCard`, `FinanceMetricCard` / `KpiCard`, `KpiRefreshIndicator`). No reinventar tamaños ni colores.

**Citar así:** *usar el estándar de [page-ui.md](page-ui.md) (títulos de sección, charts, alertas).*

Tablas AG Grid (grid, colores de celdas, CSV): [tables-ui.md](tables-ui.md) (archivo local de estándar de tablas).

**Referencia de implementación:** dashboard `/platform/finances/dashboard` (`FinancesDashboard.tsx` + `FinanceModuleFrame.tsx`). Los textos de ejemplo de este doc son los de esa página (EN).

---

## 1. Tokens

| Token | Valor | Uso |
|-------|--------|-----|
| Quick yellow | `#FDD402` | Títulos de sección, badge de módulo, acentos primarios, spinner |
| Yellow hover | `#FEE566` | Hover headers de grid (ver tables-ui) |
| Quick black | `#0A0A0A` | Fondo de página |
| Gray dark | `#1A1A1A` | Glass / cards |
| Gray light | `#888888` | Subtítulos, labels, meta |
| White | `#FFFFFF` | Título de página, títulos de chart, valores TOTAL |
| Silver | `#A5A5A5` | KPI secundarios (Invoiced, In Progress, Executed, Closing Forecast) |
| Green KPI | `#A9FD02` / emerald-400 | Series “Compliance %”, “Invoice value”, estado Loaded |
| Red | `#EF4444` / `text-red-300` | Error de página |
| Emerald | `#34D399` / `text-emerald-400` | Éxito (upload loaded) |

**Fuentes** (`web/src/app/layout.tsx` + Tailwind):

| Rol | Familia | Clase |
|-----|---------|--------|
| Títulos de página y sección, valores KPI | Outfit | `font-display` |
| Cuerpo, labels, charts, botones | Inter | `font-sans` (default) |

**Contenedor glass:** `glass-card` = `rounded-2xl border border-white/10 bg-quick-gray-dark/80 backdrop-blur-sm`.

**Casing**

| Elemento | Casing |
|----------|--------|
| Badge de módulo, título de sección (`h2`), label de filtro, título de KPI card, título de panel de tabla AG Grid | **UPPERCASE** (CSS `uppercase`; el copy puede ir Title Case en código) |
| Título de página (`h1`), título de chart (`h4`), subtítulos, botones Refresh/Show/Hide, empty states | **Title Case** o sentence case — **sin** `uppercase` |
| Headers de columna AG Grid | **UPPERCASE** (ver tables-ui) |
| Valor TOTAL en KPI | `TOTAL` (todo mayúsculas, hardcoded) |

---

## 2. Jerarquía de títulos (componentes)

### 2.1 Badge de módulo

Componente: píldora sobre el `h1` (`FinanceModuleFrame`).

| Propiedad | Valor |
|-----------|--------|
| Copy (EN) | `Finances` (`sidebar.finances`) |
| Tag | `div` inline-flex |
| Font | Inter, `text-xs`, **semibold**, **UPPERCASE**, `tracking-wider` |
| Color | `#FDD402` |
| Caja | `rounded-full border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1` |

### 2.2 Título de página (`h1`)

| Propiedad | Valor |
|-----------|--------|
| Copy (EN) | `Financial Analysis` (`finance.title`) |
| Font | Outfit, `text-3xl`, **bold**, blanco |
| Subtítulo | Inter, body, `#888888`, `mt-2 max-w-3xl` |
| Copy subtítulo (EN) | `Budget, revenue and compliance by business line (Budget Compliance, YTD, Quotes, Customers)` |
| Separador | `border-b border-quick-yellow/20 pb-6 mb-8` |

### 2.3 Título de sección (`h2`) — **Budget Compliance**, **Monthly Accumulated (YTD)**, etc.

Dos componentes equivalentes visualmente:

| Variante | Componente | Extra |
|----------|------------|--------|
| Con refresh de zona | `KpiSectionTitle` | “Updated X min ago” + botón Refresh |
| Sin refresh | `SectionTitle` | Solo título + línea |

| Propiedad | Valor |
|-----------|--------|
| Font | Outfit, `text-base` / `sm:text-lg`, **bold**, **UPPERCASE**, `tracking-wide` |
| Color | `#FDD402` |
| Línea | `border-b border-quick-yellow/20 pb-2` |
| Spacing | `mt-6 mb-4` |

Meta a la derecha (`KpiSectionTitle` solamente):

| Pieza | Estilo | Copy |
|-------|--------|------|
| Relativo | Inter `text-[10px]` tabular `#888888` | `Updated just now` / `Updated N min ago` |
| Botón | `text-[10px]` medium, border white/10, hover yellow | `Refresh` + icono `RefreshCw` 12px |

**Copy de secciones (EN) — reutilizar este tono (Title Case en i18n; el CSS pone UPPERCASE):**

| Sección | Copy EN | Componente |
|---------|---------|------------|
| Filtros (card, no h2 de sección) | `Filters` | `FinanceFiltersPanel` `h2` `text-sm` semibold UPPERCASE yellow |
| Gauges | `Month execution` | `h4` `text-sm` semibold **blanco** (no uppercase) |
| Budget Compliance | `Budget Compliance` | `KpiSectionTitle` |
| Monthly Accumulated (YTD) | `Monthly Accumulated (YTD)` | `KpiSectionTitle` |
| Commercial | `Commercial Performance YTD` | `SectionTitle` |
| New customers | `New Customers` | `SectionTitle` |
| Customers | `Customers` | `SectionTitle` |
| Quotes | `Quotes` | `SectionTitle` |

Settings (misma familia yellow uppercase `h3` `text-sm`): `System files`, `Run Analysis`, `Database updates`.

### 2.4 Título de chart (`h4` en `ChartCard`)

| Propiedad | Valor |
|-----------|--------|
| Font | Inter, `text-sm`, **semibold**, **blanco**, **sin uppercase** |
| Subtítulo | Inter `text-xs` `#888888` `mt-0.5` |
| Card | `glass-card`, header `border-b border-white/5 px-4 py-3` |
| Botón PNG | `text-[10px]` **semibold UPPERCASE** tracking-wide `#888888` → hover blanco |

**Copy de charts (EN):**

| Título | Subtítulo | Empty |
|--------|-----------|--------|
| `Total Invoiced by Month` | `YTD monthly totals with compliance overlay` | `No YTD monthly data for this period.` |
| `Invoiced by Business Line` | `Heatmap by BL and month — amount (budget compliance %); current month uses closing forecast` | `No BL heatmap data.` |
| `Commercial Performance YTD` | `Sales by BDM and month ($K)` | — |
| `New Customers YTD` | `New sales by BDM and month ($K)` | — |
| `WON Quotes History` | `Monthly WON count and invoice value (YTD)` | `No WON quotes history.` |

Eje Y (ECharts, gray `#B8B8B8`): `USD`, `%`, `Commercial sales ($K)`, `New sales ($K)`, `Count`.  
Leyendas: `Invoiced`, `Trend`, `Compliance %`, `WON count`, `Invoice value`.  
Barras mes actual (forecast): fill `#A5A5A5`; resto `#FDD402`. Trend: línea blanca dashed.

Empty de chart: icono `BarChart3` 32px gray/50; mensaje `text-sm` medium blanco; hint `text-xs` gray; botón `Reset filters` yellow `text-xs` semibold.

### 2.5 Título de panel de tabla (AG Grid)

Ver [tables-ui.md](tables-ui.md). Resumen de **copy del panel**:

| Propiedad | Valor |
|-----------|--------|
| Font título | Outfit `text-sm` / `sm:text-base` **bold UPPERCASE** blanco |
| Meta | Inter `text-xs` `#888888` → `{n} rows` |
| CSV | `text-xs` semibold yellow |
| Collapse | `Show` / `Hide` `text-xs` semibold blanco |

**Copy de paneles (EN):**

| Título | Collapse |
|--------|----------|
| `Commercial YTD table` | `fixed` (siempre abierto) |
| `New Customers YTD table` | `fixed` |
| `New customers detail` | cerrado por defecto |
| `Pending Review transactions` | cerrado |
| `Customers without BDM assignment` | cerrado |
| `Month-over-Month Invoiced Customers` | cerrado |
| `Customers Not Yet Invoiced vs Previous Month` | cerrado |
| `Quotes by BL (YTD growth)` | cerrado |
| `Customer Summary` | cerrado |

En **Month-over-Month Invoiced Customers** y **Customers Not Yet Invoiced vs Previous Month** (también Customer Summary), la columna **ASSIGNED BDM** va inmediatamente después de **BDM**. **BDM** es el comercial de la transacción; **ASSIGNED BDM** es el dueño de cuenta del catálogo `customer_quickbooks`.

Excepción HTML `fin-table` (`FinanceDataTable`): título **no** uppercase — Inter `font-semibold text-white` (Title Case). Ejemplo: `YTD invoiced by business line`.

---

## 3. KPI cards (`FinanceMetricCard`)

Label: Inter **UPPERCASE** `tracking-widest` `#888888`.  
Valor: Outfit **bold** `leading-none`, color = `accentColor`.  
Dot 8px esquina superior derecha = `accentColor`.

| Variante | Label size | Valor | Uso |
|----------|------------|-------|-----|
| `prominent` | `text-[10px]` | `text-2xl sm:text-3xl` | Budget Compliance |
| default | `text-[10px]` | `text-2xl sm:text-3xl` | — |
| `compact` | `text-[9px]` | `text-lg` | YTD BL, Quotes, Customers |
| `splitDetails` | `text-[10px]` | `text-2xl sm:text-3xl` + detalles a la derecha | Commercial / New Customers |

**Copy KPI Budget Compliance (EN):**

| Label | Acento |
|-------|--------|
| `Total Budget` | `#FDD402` |
| `Total Invoiced` | `#A5A5A5` |
| `In Progress` | `#A5A5A5` |
| `Total Executed` | `#A5A5A5` |
| `Closing Forecast` | `#A5A5A5` |
| `% Compl. Forecast` | `#FDD402` |

Valores dinero: `$` + `en-US` sin decimales (`formatUsd`). Porcentaje: `12.3%` (`formatPct`).

Líneas de detalle (Inter, color acento ~80%):

| Copy | Dónde |
|------|--------|
| `{share}%` p. ej. `34.2%` | YTD BL compact |
| `Avg. growth: +12.3%` / `Avg. growth: —` | YTD / Commercial |
| `Avg. monthly: $1,200` | Commercial / New Customers |
| `New customers: 12` | New Customers |
| `TOTAL` + `100.0%` | Card total YTD, acento `#FFFFFF` |

---

## 4. Filtros y gauges

**Card filtros** (`glass-card p-4 mb-6`):

| Pieza | Copy EN | Estilo |
|-------|---------|--------|
| Título | `Filters` | `text-sm` semibold UPPERCASE yellow `tracking-wider` |
| Label | `Analysis Month`, `Business line` | `text-[10px]` semibold UPPERCASE gray |
| Select | valor periodo / BL | `text-sm` blanco, bg black/60 |
| Botón | `Refresh` | `text-xs` medium gray, hover blanco |
| Meta | `Updated …` | `text-[10px]` gray |

**Gauges** (`glass-card`):

| Label EN | Valor |
|----------|--------|
| `Work days` / `Cutoff days` / `Remaining days` | Outfit `text-xl` bold blanco |
| `Month % execution` | barra yellow→emerald + `text-base` bold yellow (`98.5%`) |
| Título bloque | `Month execution` — `h4` `text-sm` semibold blanco |

Labels de gauge: `text-[10px]` semibold UPPERCASE gray.

---

## 5. Alertas, loading, empty

| Tipo | Copy EN | Estilo |
|------|---------|--------|
| Recalc stream | `Recalculating finance analytics…` | `KpiRefreshIndicator`: `text-xs` medium gray, barra yellow, `%` yellow `text-[10px]` |
| Spinner página | — | círculo 32px `border-2 border-quick-yellow border-t-transparent` |
| Error | mensaje API | `glass-card border-red-400/30 text-red-300 p-4` |
| Empty periodo | `No finance data for this period.` | `glass-card p-6 text-quick-gray-light` |
| Error tabla | `Failed to load table` | `text-sm text-red-300` dentro del panel |
| Upload OK | `Loaded: {n} rows` | `text-xs` semibold `text-emerald-400` |
| Upload in progress | `Uploading…` | `text-xs` gray + spinner yellow |
| Analysis hint | `Analysis may take several minutes. You can close or reload this page; the job keeps running in the background.` | `text-xs` gray |

Refetch: el bloque de datos baja a `opacity: 0.85`.

---

## 6. Botones recurrentes

| Botón | Estilo | Copy |
|-------|--------|------|
| Refresh (filtros) | border white/10, `text-xs` | `Refresh` |
| Refresh (sección) | más chico `text-[10px]` | `Refresh` |
| PNG | `text-[10px]` UPPERCASE | `PNG` |
| CSV | yellow `text-xs` semibold | `CSV` |
| Show / Hide tabla | `text-xs` semibold | `Show` / `Hide` |
| Paginación | `text-xs` blanco/55 | `Prev` / `Next` · `Page N of M` |

---

## 7. Receta — otra página

1. Citar [page-ui.md](page-ui.md) y, si hay grillas, [tables-ui.md](tables-ui.md).
2. Frame: badge UPPERCASE yellow + `h1` Outfit blanco + subtítulo gray.
3. Secciones: `KpiSectionTitle` o `SectionTitle` — Outfit UPPERCASE `#FDD402`.
4. Charts: `ChartCard` — título Inter blanco Title Case; subtítulo gray `text-xs`.
5. KPI: label UPPERCASE gray 9–10px; valor Outfit; acento yellow vs silver vs white.
6. Tablas lazy: panel Outfit UPPERCASE blanco; grid según tables-ui.
7. Empty/error/loading: textos sentence case; spinner yellow; error `text-red-300`.
8. No mezclar: no poner el `h2` de sección en blanco; no poner el título de chart en yellow uppercase.

---

## 8. Componentes a reutilizar (no copiar CSS)

```
web/src/components/kpi/KpiSectionTitle.tsx
web/src/components/kpi/KpiCard.tsx          → SectionTitle
web/src/components/kpi/charts/ChartCard.tsx
web/src/components/kpi/KpiRefreshIndicator.tsx
web/src/components/finance/FinanceMetricCard.tsx
web/src/components/finance/FinanceModuleFrame.tsx   → patrón de h1 + badge
web/src/components/finance/LazyFinanceTable.tsx     → tables-ui
```
