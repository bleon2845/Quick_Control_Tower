# Cards — UI (estándar visual y técnico)

Patrón de **tarjetas métricas** de dashboard (referencia de implementación: **Budget Compliance** en Finances).  
Al crear tarjetas de este tipo en **otra página**, citar este documento y reutilizar los componentes; no reimplementar gradientes, tamaños ni hover.

**Citar así:** *usar el estándar de [cards-ui.md](cards-ui.md) (KPI / metric cards / `FinanceMetricCard`).*

Chrome de página (títulos, charts, filtros, alertas): [page-ui.md](page-ui.md).  
Tablas AG Grid: [tables-ui.md](tables-ui.md).
Gráficos ECharts: [graphs-ui.md](graphs-ui.md).

---

## 1. Cuándo usar este patrón

| Caso | Patrón | Componente |
|------|--------|------------|
| KPI de dashboard (monto, %, conteo, ranking por BL/BDM) | **Metric card** (este doc) | `FinanceMetricCard` + `FinanceMetricCardRow` |
| KPI operativo Inbound/Outbound con delta vs periodo anterior | **KpiCard** (misma familia visual) | `KpiCard` + `KpiGrid` |
| Estado de warehouse con reverso (prioridad) | **Flip card** Warehouse | `OperationalStatusCard` — no es este patrón |
| Embudo comercial (cara count / cara amount) | **Flip card** Commercial | `FunnelFlipCard` — no es este patrón |
| Contenedor de filtros, chart o tabla | **Glass panel** | `glass-card` / `ChartCard` / `ops-table-panel` — no es una metric card |

**Regla:** un número destacado + label UPPERCASE + acento de color → `FinanceMetricCard` (Finances / Transport) o `KpiCard` (Inbound / Outbound). No usar `glass-card` plano para KPIs. No inventar una tercera familia de tarjetas.

---

## 2. Stack

| Pieza | Valor |
|-------|--------|
| Runtime | Next.js 15, React 19, client component (`"use client"`) |
| Estilos | TailwindCSS + `style={{}}` solo para acento dinámico (`accentColor` hex) |
| Fuentes | Inter (`font-sans`) en label y valor |
| Tokens | Tailwind `ledger.*` — ver [page-ui.md](page-ui.md). La plataforma renderiza `LedgerCard` |
| Tema | `useUiTheme()` es `"ledger"` dentro de `AppShell`. `DarkCard` queda en el archivo y no se muestra |
| Formato de números | `web/src/lib/kpiFormat.ts` (`formatUsd` en `FinanceMetricCard.tsx`, `formatPct`, `formatNumber`) |
| i18n | labels de sección vía `t(...)`; labels de KPI en Finances van en EN en el componente (Title Case; CSS pone UPPERCASE) |
| Interacción | **display-only** (no botón, no navegación) |

No hay CSS dedicado de cards. Los tokens viven en el componente.

---

## 3. Capas de código

```
FinanceMetricCardRow     → grid auto-fit, gap, mb-6
  └─ FinanceMetricCard   → label + valor + (opcional) lines / subtitle + dot
```

Inbound / Outbound:

```
KpiGrid                  → grid 3 / 4 / 5 columnas, gap-3
  └─ KpiCard             → misma anatomía + delta Lucide (opcional)
```

| Archivo | Responsabilidad |
|---------|-----------------|
| `web/src/components/finance/FinanceMetricCard.tsx` | Card canónica + `formatUsd` + `avgGrowthLabel` + row |
| `web/src/components/kpi/KpiCard.tsx` | Variante operativa (acentos Tailwind fijos + delta) |
| `web/src/lib/kpiFormat.ts` | `en-US`, enteros, `%` a 1 decimal |
| `api/app/services/finance/summary_service.py` | Payload de cards YTD / BDM / quotes / customers |
| `services/finance_newcustomer_gauges.py` | `card_ranking_colors` (verde / amarillo / rojo) |

Para **otra página:** importar `FinanceMetricCard` (o `KpiCard` si hay delta vs periodo). No copiar el JSX.

---

## 4. Anatomía

```
┌─────────────────────────────────────┐
│  LABEL                      [icon]  │  Inter 11px semibold UPPERCASE ink-2
│  $1,234,567                         │  Inter 25px (22px compact) semibold ink
│  detalle · delta                    │  11.5px ink-2; growth en su propia línea
│  ████░░░░  barra 4px                │  solo si hay progreso
└─────────────────────────────────────┘
```

| Pieza | Detalle |
|-------|---------|
| Shell | Blanca, borde `ledger-rule`, radio 6 px, sombra `0 1px 2px rgba(28,27,25,.05)`, borde izquierdo 3 px |
| Label | Inter 11 px, semibold, mayúsculas, `ledger-ink-2` |
| Valor | Inter, semibold, tabular, `ledger-ink`. No usa el color de acento |
| Icono | Chip 28 px opcional, tintado por estado |
| Avg. growth | Línea aparte. Color `pos` / `neg` / `mid` según el signo |
| Hover | Ninguno. La tarjeta no es un botón |

El borde izquierdo sale de `accentToStatus`: `#4ADE80` positivo, `#FF5C5C` negativo, `#FFFFFF` tinta, `#A5A5A5` neutro, `#FDD402` medio. Un hex desconocido cae en medio. Los cinco colores de embudo (`LEDGER_COLORS.funnel`) usan su propio borde.

`KpiCard` sigue la misma superficie Ledger (borde de estado, valor en tinta).

---

## 5. Variantes (`FinanceMetricCard`)

| Prop | Label | Valor | Padding | Detalle | Uso |
|------|-------|-------|---------|---------|-----|
| `prominent` | `text-[10px]` | `text-2xl sm:text-3xl` | `px-3 py-5` | — | Budget Compliance (6 KPIs) |
| default | `text-[10px]` | `mt-2 text-2xl sm:text-3xl` | `p-4 sm:p-5` | `mt-1 text-xs` | — |
| `compact` | `text-[9px]` | `text-lg` | `p-3` | `mt-0.5 text-[10px]` | YTD BL, Quotes, Customers |
| `splitDetails` | `text-[10px]` | `text-xl sm:text-2xl 2xl:text-3xl` | `p-4 sm:p-5` | a la **derecha** si cabe; si no, debajo. `text-xs sm:text-sm`, `break-words`, **sin** `whitespace-nowrap` | Commercial / New Customers |

Una sola variante por fila. No mezclar `prominent` y `compact` en el mismo `FinanceMetricCardRow`.

### 5.1 Fila (`FinanceMetricCardRow`)

| Prop | Grid | Gap | Margin |
|------|------|-----|--------|
| default / `prominent` | `repeat(auto-fit, minmax(120px, 1fr))` | `gap-2` | `mb-6` |
| `splitDetails` | `repeat(auto-fit, minmax(min(100%, 16.5rem), 1fr))` | `gap-2` | `mb-6` |

Clases: `grid w-full`. Las cards no tienen `min-height` fijo: el contenido define la altura.

`splitDetails` usa `flex-wrap`: el monto **no se encoge** (`shrink-0`); si Avg. monthly / growth no caben a la derecha, bajan a la siguiente línea. No usar `whitespace-nowrap` en esas lines (con zoom se superponían al monto).

### 5.2 `KpiGrid` (Inbound / Outbound)

`grid gap-3` + columnas:

| `cols` | Breakpoints |
|--------|-------------|
| 3 | `sm:grid-cols-2 lg:grid-cols-3` |
| 4 | `sm:grid-cols-2 lg:grid-cols-4` |
| 5 | `sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5` |

---

## 6. Color y fondo

La superficie es blanca. El estado va en el borde izquierdo y en la insignia, no en un degradado. El texto del valor es siempre tinta.

Acento por defecto histórico `#FDD402` (se lee como estado medio: borde `#FDD402`, texto de insignia `#8A6400`). Ramas:

### 6.1 Acento genérico (yellow, ranking, amber, green hex)

| Superficie | Valor |
|------------|--------|
| Border | `{accentColor}55` (hex + alpha ~33%) |
| Fondo | `linear-gradient(135deg, {accentColor}22, rgba(0,0,0,0.55))` |
| Valor + dot | `accentColor` sólido |
| Lines (`splitDetails` / subtitle) | `{accentColor}cc` (~80%) |
| Lines (stack default) | `{accentColor}aa` (~67%) |

### 6.2 Silver `#A5A5A5` (KPIs secundarios Budget Compliance)

| Superficie | Valor |
|------------|--------|
| Border | `rgba(165,165,165,0.35)` |
| Fondo | `linear-gradient(135deg, rgba(165,165,165,0.18), rgba(0,0,0,0.55))` |
| Valor + dot | `#A5A5A5` |

Uso: Total Invoiced, In Progress, Total Executed, Closing Forecast.

### 6.3 White `#FFFFFF` (TOTAL / total de conteo)

| Superficie | Valor |
|------------|--------|
| Border | `rgba(255,255,255,0.15)` |
| Fondo | `linear-gradient(135deg, rgba(255,255,255,0.08), rgba(0,0,0,0.55))` |
| Valor + dot | `#FFFFFF` |
| Lines / subtitle | `rgba(255,255,255,0.7)` / `0.75` |

Uso: card `TOTAL` YTD, `Total Customers`.

### 6.4 Paleta permitida

| Token | Hex | Uso |
|-------|-----|-----|
| Yellow (primario / presupuesto / %) | `#FDD402` | Total Budget, % Compl. Forecast, ranking medio |
| Silver (secundario) | `#A5A5A5` | Invoiced, In Progress, Executed, Forecast |
| White (total) | `#FFFFFF` | TOTAL, Total Customers |
| Green KPI | `#A9FD02` | Transport (margen / positivo fijo) |
| Green ranking (backend) | `#4ade80` | Mayor participación (`card_ranking_colors`) |
| Red | `#EF4444` | Transport (alertas) |
| Red ranking (backend) | `#ff5c5c` | Menor participación |
| Amber | `#FBBF24` | Transport (warning) |
| Emerald 400 (KpiCard) | Tailwind `emerald-400` | Delta positivo / accent `green` |
| Red 400 (KpiCard) | Tailwind `red-400` | Delta negativo / accent `red` |

**Ranking YTD / BDM** (`card_ranking_colors`): mayor = `#4ade80`, menor = `#ff5c5c`, resto = `#FDD402`. Un solo ítem o empate → todos yellow. El frontend no recalcula el ranking.

**KpiCard** (clases, no hex libre):

| `accent` | Border / fondo | Valor / dot |
|----------|----------------|-------------|
| `yellow` | `border-quick-yellow/35` `from-quick-yellow/15 to-quick-black/60` | `text-quick-yellow` |
| `green` | `border-emerald-400/35` `from-emerald-400/10 to-quick-black/60` | `text-emerald-400` |
| `red` | `border-red-400/35` `from-red-400/10 to-quick-black/60` | `text-red-400` |
| `neutral` | `border-white/10` `from-white/5 to-quick-black/60` | valor blanco, dot `#888888` |
| `plain` | `border-white/10 bg-quick-black/40` — **sin** dot ni gradiente de acento | valor blanco |

`deltaDrivesAccent`: el color de la card sigue `delta.sentiment` (positive → green, negative → red, else yellow).

---

## 7. Tipografía y copy

Fuentes: Inter y Outfit vía `web/src/app/layout.tsx` (`--font-inter`, `--font-outfit`).

| Elemento | Font | Size | Weight | Color | Casing |
|----------|------|------|--------|-------|--------|
| Label / title | Inter | 10px (`compact` 9px) | 600 | `#888888` | **UPPERCASE** + `tracking-widest` |
| Valor | Outfit | ver variantes | 700 | acento | números; `TOTAL` en label |
| Subtitle | Inter | `text-xs` (`compact` 10px) | 400 | acento ~80% | sentence case |
| Lines | Inter | ver variantes | 400 | acento ~67–80% | sentence case |
| Delta `KpiCard` | Inter | `text-sm` | 600 | emerald / red / yellow | `+12.3%` |
| Prior / comparison | Inter | `text-[10px]` | 400 | `#888888` | `Prior: …` |

### 7.1 Formato de valores

| Tipo | Función | Ejemplo |
|------|---------|---------|
| Dinero | `formatUsd` → `$` + `formatNumber` (`en-US`, sin decimales) | `$1,234,567` |
| Porcentaje KPI | `formatPct` | `12.3%` |
| Share en line | `{n.toFixed(1)}%` | `34.2%` |
| Conteo | `formatNumber` o `toLocaleString()` | `12` |
| Growth vacío | `avgGrowthLabel(null)` | `Avg. growth: —` |
| Growth | signo `+` solo si ≥ 0 | `Avg. growth: +12.3%` |

No calcular montos en el frontend si el API ya los envía formateados (`quotesCards` / `customerCards`).

### 7.2 Copy Finances (EN) — reutilizar el tono

**Budget Compliance** (`prominent`):

| Label | Acento |
|-------|--------|
| `Total Budget` | `#FDD402` |
| `Total Invoiced` | `#A5A5A5` |
| `In Progress` | `#A5A5A5` |
| `Total Executed` | `#A5A5A5` |
| `Closing Forecast` | `#A5A5A5` |
| `% Compl. Forecast` | `#FDD402` |

**YTD compact:** label = nombre BL; lines = `{share}%`, `Avg. growth: …`; card total label `TOTAL`, acento `#FFFFFF`, lines `100.0%` + growth.

**splitDetails Commercial:** `Avg. monthly: $…`, `Avg. growth: …`.  
**splitDetails New Customers:** `New customers: n`, `Avg. monthly: $…`.

**Customers compact:** `Total Customers` (white) + una card por BL.  
**Quotes compact:** label/value/subtitle vienen del API (`subtitle` opcional).

---

## 8. Hover, focus y movimiento

Las metric cards de Finances / Transport / Inbound / Outbound **no tienen hover**. No son clickeables. No usar `cursor-pointer`, `scale`, `shadow-lg` ni `hover:bg-*` en este patrón.

| Estado | Comportamiento |
|--------|----------------|
| Default | Gradiente + border de acento (arriba) |
| Hover | **ninguno** |
| Active / pressed | **ninguno** |
| Focus | no aplica (no es control) |
| Disabled | no aplica |

`KpiCard` igual: sin hover. El delta no anima.

### 8.1 Si la card **debe** ser clickeable (excepción)

No es el caso actual. Si otra página necesita navegación o drill-down:

1. Usar `<button type="button">` (o `<Link>`) envolviendo la misma anatomía; no un `div` clickeable.
2. Transición: `transition-colors duration-200` (no bounce, no `active:scale`).
3. Hover: subir opacidad del border hacia el acento (`border-quick-yellow/50` o `{accent}88`) y fondo un paso más claro (`from-quick-yellow/20`). **No** cambiar el color del valor.
4. Focus: `focus:outline-none focus-visible:ring-2 focus-visible:ring-quick-yellow/60` (mismo anillo que Warehouse).
5. Cursor: `cursor-pointer`.
6. Seguir siendo `rounded-xl`; no añadir sombra amarilla tipo `btn-primary`.

### 8.2 Familias interactivas (fuera de este estándar)

| Componente | Interacción | Hover / motion |
|------------|-------------|----------------|
| `OperationalStatusCard` | click = flip 180° Y, 500ms | `focus-visible:ring-2 ring-quick-yellow/60`; no hover de color |
| `FunnelFlipCard` | flip controlado por el grid padre | `transition-transform duration-500` |
| `ChartCard` | el **marco** no tiene hover; el botón PNG sí | PNG: `hover:border-quick-yellow/30 hover:text-white` |
| `glass-card` filtros | no hover en el panel | — |

No copiar el flip 3D a KPIs de Finances.

---

## 9. Inventario

### 9.1 Finances (`FinanceMetricCard`) — referencia canónica

| Sección | Variante | Fila | Cards |
|---------|----------|------|-------|
| Budget Compliance | `prominent` | `prominent` | 6 fijas (tabla §7.2) |
| Monthly Accumulated (YTD) | `compact` | default | 1 por BL + `TOTAL` |
| Commercial Performance YTD | `splitDetails` | `splitDetails` | 1 por BDM |
| New Customers | `splitDetails` | `splitDetails` | 1 por BDM |
| Customers | `compact` | default | Total + BL |
| Quotes | `compact` | default | status cards del API |

Referencia de implementación: `FinancesDashboard.tsx` + `accentColor="#FDD402"` en Total Budget.

### 9.2 Transport (`BrokerageDashboard.tsx`)

Misma card. Acentos locales: yellow / silver / green `#A9FD02` / red `#EF4444` / amber `#FBBF24` / white.

### 9.3 Inbound / Outbound (`KpiCard`) — referencia operativa

Misma familia visual que Finances + `delta` (Lucide `TrendingUp` / `TrendingDown` / `Minus` **14px** / `h-3.5 w-3.5`). Grid vía `KpiGrid`. **No hover.** Implementación: `web/src/components/kpi/KpiCard.tsx`.

**Anatomía Outbound (copiar estos tokens, no el JSX):**

| Pieza | Font | Size | Weight | Color | Casing |
|-------|------|------|--------|-------|--------|
| Label | Inter | 10px | 600 | `#888888` | UPPERCASE + `tracking-widest` |
| Valor | Outfit | `text-2xl` / `sm:text-3xl` | 700 | acento (o blanco si `plain`) | números `en-US` |
| Dot | — | 8px | — | mismo acento, `opacity-80` | esquina `right-3 top-3` |
| Sublabel | Inter | `text-xs` (12px), `leading-5`, `min-h-5` | 400 | `#888888` | `n / n` o `n orders` |
| Delta % | Inter | `text-sm` (14px) | 600 | emerald-400 / red-400 / yellow | `+12.3%` + icono 14px |
| Prior / comparison | Inter | 10px | 400 | `#888888` | `Prior: …` |

Shell: `rounded-xl` (12px), `p-4 sm:p-5`, `relative overflow-hidden`. Gap del grid: `gap-3`.

**Acentos Tailwind (hex de referencia):**

| `accent` | Border | Fondo (br) | Valor + dot | Hex valor |
|----------|--------|------------|-------------|-----------|
| `yellow` | `border-quick-yellow/35` | `from-quick-yellow/15 to-quick-black/60` | `text-quick-yellow` / `bg-quick-yellow` | `#FDD402` |
| `green` | `border-emerald-400/35` | `from-emerald-400/10 to-quick-black/60` | `text-emerald-400` | ≈ `#34D399` |
| `red` | `border-red-400/35` | `from-red-400/10 to-quick-black/60` | `text-red-400` | ≈ `#F87171` |
| `neutral` (default si no hay accent) | `border-white/10` | `from-white/5 to-quick-black/60` | blanco / dot `#888888` | `#FFFFFF` |

Outbound usa `deltaDrivesAccent` en **todas** las cards: el color de shell/valor sigue `delta.sentiment` (positive → green, negative → red, else yellow). El `accent` inicial es fallback visual (On Time green, Late red, Total Orders yellow) hasta que llega el delta.

Formato: conteos `formatNumber`; % `formatPct` (1 decimal); promedios `formatDecimal(..., 1)`.

**No es metric card:** `HelpPanel` (borde `blue-400/20`, título `text-blue-300` Inter semibold, body gray) — solo copy de metodología. `ValueStreamMap` — ver [outbound.md](../modules/outbound.md).

#### 9.3.1 Outbound — inventario (`OutboundDashboard.tsx`)

Ruta: `/platform/customer-kpi/outbound`.

**Orders Compliance** — `KpiSectionTitle` (Outfit UPPERCASE yellow) + `KpiGrid cols={3}` o `{5}` si LANDERS.

| Label | Valor | Sublabel | Accent inicial | Delta |
|-------|-------|----------|----------------|-------|
| `Total Orders` | `formatNumber(total_orders)` | reserva espacio (`reserveSublabelSpace`) | `yellow` | `total_orders` |
| `On Time` | `formatPct(on_time_pct)` | `{on_time_orders} / {total_orders}` | `green` | `on_time_pct` |
| `Late` | `formatPct(late_pct)` | `{late_orders} / {total_orders}` | `red` | `late_pct` |
| `Cutoff On Time` | `formatPct(cutoff_on_time_pct)` | `{n} orders` | `green` | solo LANDERS |
| `Cutoff Late` | `formatPct(cutoff_late_pct)` | `{n} orders` | `red` | solo LANDERS |

**Orders Lines & Quantity** — `SectionTitle` + `KpiGrid cols={4}`. Accent inicial **neutral** (blanco); el delta pinta green/red/yellow.

| Label | Valor | Delta |
|-------|-------|-------|
| `Total Lines` | `formatNumber` | `total_lines` |
| `Avg Lines / Order` | `formatDecimal(..., 1)` | `avg_lines_per_order` |
| `Total Quantity` | `formatNumber` | `total_quantity` |
| `Avg Quantity / Order` | `formatDecimal(..., 1)` | `avg_quantity_per_order` |

Para **otra página operativa** (conteos + % + delta vs periodo): copiar esta receta (`KpiCard` + `KpiGrid` + `deltaDrivesAccent`). No usar `FinanceMetricCard` aquí.

#### 9.3.2 Inbound — inventario breve

Misma `KpiCard`. Primera fila: Total Orders / On Time / Late (igual que Outbound). Segunda fila 5 cards: Quantity Expected, Quantity Received, Quantity Pending, Lines, `% Quantity Received`. Referencia: `InboundDashboard.tsx`.

---

## 10. Receta — otra página

1. Citar [cards-ui.md](cards-ui.md). Chrome: [page-ui.md](page-ui.md). Tablas: [tables-ui.md](tables-ui.md).
2. Importar `FinanceMetricCard` + `FinanceMetricCardRow` (o `KpiCard` + `KpiGrid` si hay delta).
3. Elegir **una** variante por fila (`prominent` / `compact` / `splitDetails`).
4. Label UPPERCASE gray 9–10px; valor Outfit; acento yellow vs silver vs white (o ranking del backend).
5. Dinero con `formatUsd`; % con `formatPct`. No `toFixed` ad hoc en montos.
6. Sin hover, sin click, sin `glass-card` como KPI.
7. Si hay ranking, colores en el API (`card_ranking_colors`); el cliente solo pinta `accentColor`.

---

## 11. Prohibido

- Nueva card con `rounded-2xl`, `glass-card` o fondo `#1A1A1A` sólido para un KPI.
- Label Outfit o valor Inter.
- Label sin `uppercase` / `tracking-widest`.
- Hover, scale, glow o `cursor-pointer` en metric cards no clickeables.
- `whitespace-nowrap` en lines de `splitDetails` (el monto se superpone a Avg. monthly / growth con zoom).
- Colores fuera de la paleta §6.4 (p. ej. azul primario, purple).
- Recalcular ranking o highlights de color en el cliente.
- Mezclar `KpiCard` y `FinanceMetricCard` en la misma fila.
- Flip 3D en KPIs financieros.
- Iconos Lucide en `FinanceMetricCard` (el delta es solo `KpiCard`).
- Copiar el JSX a `web/src/components/{modulo}/` si el look debe ser idéntico: **importar**.

---

## 12. Relación con otros docs

| Doc | Relación |
|-----|----------|
| [page-ui.md](page-ui.md) | Títulos de sección, charts, filtros, alertas; apunta aquí para KPI cards |
| [graphs-ui.md](graphs-ui.md) | ECharts / `ChartCard` (bar, combo, heatmap, pie) |
| [tables-ui.md](tables-ui.md) | Paneles AG Grid (no son cards de métrica) |
| [Finances.md](../modules/Finances.md) | Dónde se usan las cards y de qué API salen |
| [Transport.md](../modules/Transport.md) | Reuso de `FinanceMetricCard` |
| [Inbound.md](../modules/Inbound.md) / [Outbound.md](../modules/Outbound.md) | `KpiCard` |
| [Warehouse.md](../modules/Warehouse.md) | Flip cards de status (otra familia) |
| [enterprise-module-standards-ui-api.md](enterprise-module-standards-ui-api.md) | Módulos nuevos: Fase A incluye KPI cards |

**Referencia canónica Finances:** `FinanceMetricCard` `prominent` + `accentColor="#FDD402"` (Total Budget) en `FinancesDashboard.tsx`.  
**Referencia canónica operativa:** `KpiCard` + `KpiGrid` en `OutboundDashboard.tsx` (Orders Compliance).
