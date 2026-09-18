# Graphs — UI (estándar visual y técnico)

Patrón de **gráficos de dashboard** (referencia de implementación: **Total Invoiced by Month** en Finances).  
Al crear gráficos en **otra página**, citar este documento y reutilizar `ChartCard` + `LazyEChart` + tema `qct`; no reimplementar ECharts ni paletas.

**Citar así:** *usar el estándar de [graphs-ui.md](graphs-ui.md) (ECharts / `ChartCard`).*

Chrome de página (títulos de sección, filtros, alertas): [page-ui.md](page-ui.md).  
KPI cards: [cards-ui.md](cards-ui.md).  
Tablas AG Grid: [tables-ui.md](tables-ui.md).

---

## 1. Cuándo usar este patrón

| Caso | Tipo ECharts | Función / archivo |
|------|----------------|-------------------|
| Serie temporal de un valor (conteo, unidades, pallets) | **bar** vertical | `volumeTrendOption`, `weekdayBarOption`, `newClientsOption` |
| Dos series superpuestas (expected vs received) | **bar** overlap (`barGap: "-100%"`) | `expectedReceivedOption` |
| Mix / share de un total | **pie** donut | `channelPieOption` |
| Valor + % en el mismo eje X | **combo** bar + line (2 yAxis) | `ytdMonthlyTotalOption`, `quotesWonHistoryOption`, `ordersOnTimeOption`, `monthlyDespatchedOption`, `monthlyInFullOption` |
| Ranking / top N | **bar** horizontal | `top10BarOption` |
| Comparar categorías lado a lado (BDM × mes, LTL vs FTL) | **bar** agrupado | `bdmGroupedBarOption`, `monthlyServicesOption` |
| Matriz categoría × mes (monto + %) | **heatmap** | `ytdBlHeatmapOption` |
| Tendencia de varios actores | **line** (smooth opcional) | `repTrendOption`, `clientCumulativeOption` |
| Volumen por estado / día (Warehouse) | **bar** stacked + **scatter** bubble | `buildStackedBlockBarOption`, `buildBubbleOption` |

**Regla:** un gráfico de dashboard va dentro de `ChartCard` + `LazyEChart`. No usar Recharts, Chart.js ni `<canvas>` crudo. Gauges HTML de Finances (`ComplianceGauges`) no son este patrón — ver [page-ui.md](page-ui.md) §4.

---

## 2. Stack

| Pieza | Valor |
|-------|--------|
| Librería | `echarts` **6.1.0** + `echarts-for-react` **3.0.6** |
| Import | tree-shake en `echartsCore.ts` — **no** `import * as echarts from "echarts"` completo |
| Charts registrados | `BarChart`, `LineChart`, `PieChart`, `HeatmapChart`, `ScatterChart` |
| Componentes | Grid, Legend, Tooltip, Title, Dataset, VisualMap, Graphic |
| Renderer | Canvas (`opts.renderer = "canvas"`) |
| Tema | `qct` (`ensureQctTheme()` / `QCT_CHART_THEME`) |
| Wrapper | `ChartCard` → `LazyEChart` → `EChart` |
| Skeleton | `ChartSkeleton` (`bar` \| `line` \| `pie` \| `combo`) |
| Export | `echarts.getDataURL` PNG, `pixelRatio: 2`, fondo `#1a1a1a` |
| Motion | `chartMotion`: animación 280ms si ≤24 puntos; **off** si >24 |

No hay CSS de charts. Tokens en `theme.ts`. Options por módulo en `*/charts/options.ts`.

---

## 3. Capas de código

```
ChartCard                 → glass-card, h4, subtitle, PNG, empty
  └─ LazyEChart           → IntersectionObserver + skeleton
       └─ EChart          → ReactEChartsCore + tema qct + exportPng
```

| Archivo | Responsabilidad |
|---------|-----------------|
| `web/src/components/kpi/charts/ChartCard.tsx` | Marco, título, empty, botón PNG |
| `web/src/components/kpi/charts/LazyEChart.tsx` | Lazy mount (`rootMargin` 200px) |
| `web/src/components/kpi/charts/EChart.tsx` | Instancia, `notMerge`, `replaceMerge: ["series"]` |
| `web/src/components/kpi/charts/echartsCore.ts` | `echarts.use`, tema `qct`, `chartMotion` |
| `web/src/components/kpi/charts/theme.ts` | `QCT_COLORS`, `ECHART_BASE`, axis / legend / tooltip |
| `web/src/components/kpi/charts/ChartSkeleton.tsx` | Placeholder pulse |
| `web/src/components/kpi/charts/options.ts` | Inbound / Outbound |
| `web/src/components/finance/charts/options.ts` | Finances (referencia canónica combo + heatmap) |
| `web/src/components/brokerage/charts/options.ts` | Transport |
| `web/src/components/commercial/charts/options.ts` | Commercial combo |
| `web/src/components/operational-overview/operationalOverviewChartOptions.ts` | Warehouse stacked / bubble |

Para **otra página:** importar `ChartCard` + `LazyEChart`. Añadir una función `*Option()` en `web/src/components/{modulo}/charts/options.ts` usando `QCT_COLORS` / `ECHART_BASE`. No duplicar el tema.

---

## 4. `ChartCard` (chrome)

| Pieza | Valor |
|-------|--------|
| Shell | `glass-card overflow-hidden transition-all duration-300 ease-out` |
| Header | `border-b border-white/5 px-4 py-3`, flex título / PNG |
| Título `h4` | Inter, `text-sm`, **semibold**, **blanco**, **Title Case** — **sin** `uppercase` |
| Subtítulo | Inter `text-xs` `#888888` `mt-0.5` |
| Body | `p-4`, `minHeight` = prop `height` (default **320**) |
| PNG | `text-[10px]` **semibold UPPERCASE** tracking-wide `#888888`; icono `Download` 14px |
| PNG hover | `hover:border-quick-yellow/30 hover:text-white` |
| PNG condición | solo si `exportFilename` y **no** `empty` |
| Marco hover | **ninguno** (la transición es para opacity al refetch) |

**Casing:** el `h4` es Title Case. No poner el título del chart en yellow ni en UPPERCASE (eso es `h2` de sección).

**Título solo en `ChartCard`.** No duplicar con `title` de ECharts. Excepciones legacy (no copiar):

| Función | Título interno ECharts | Motivo |
|---------|------------------------|--------|
| `volumeTrendOption` | métrica (`Units` / `Orders` / `Pallets`) | label de la serie activa |
| `dealsCreatedComboOption` | mismo texto que el `ChartCard` | residual; no repetir en charts nuevos |

### 4.1 Empty state

| Pieza | Estilo |
|-------|--------|
| Caja | `rounded-lg border-dashed border-white/10 bg-quick-black/30 px-6 py-10` |
| Icono | Lucide `BarChart3` 32px `text-quick-gray-light/50` |
| Mensaje | Inter `text-sm` **medium** blanco |
| Hint | Inter `text-xs` `#888888` |
| Reset | `text-xs` semibold yellow, border yellow/30, `hover:bg-quick-yellow/10` → copy `Reset filters` |

Default `emptyMessage`: `No data for the selected filters.`

### 4.2 PNG

`exportFilename` kebab-case **sin** `.png` (se añade al descargar). Fondo export `#1a1a1a` (gray-dark), no transparente.

Ejemplos: `finance-ytd-monthly`, `outbound-channel-pie`, `commercial-deals-created-open`.

### 4.3 Skeleton

Pasar `skeletonVariant` alineado al tipo:

| Variante | Usar cuando |
|----------|-------------|
| `bar` | barras, heatmap (no hay variant heatmap), horizontal, grouped |
| `line` | líneas / area |
| `pie` | donut |
| `combo` | bar + line (2 ejes) |

---

## 5. Paleta ECharts (`QCT_COLORS`)

Fuente: `web/src/components/kpi/charts/theme.ts`. Tema registrado: serie 0..4 = yellow, green, yellowLight, brown, gray.

| Token | Hex / CSS | Uso |
|-------|-----------|-----|
| `yellow` | `#FDD402` | Barras primarias (invoiced, orders, WON count, received) |
| `yellowLight` | `#FFE96A` | 3ª serie del tema |
| `green` | `#A9FD02` | Líneas de % / invoice value / on-time |
| `brown` | `#473B01` | Barras secundarias (Expected overlay, Items) |
| `gray` | `#B8B8B8` | Ejes, leyenda, `textStyle` |
| `dark` | `#1a1a1a` | Borde de pie, PNG background |
| `grid` | `rgba(255,255,255,0.08)` | axisLine + splitLine **dashed** |
| `text` | `#B8B8B8` | labels de eje |
| `textLight` | `#ffffff` | tooltip, algunos datalabels de línea |
| Forecast / mes actual | `#A5A5A5` | barra “closing forecast” (Finances) |
| Trend | `#FFFFFF` dashed | línea de tendencia |
| Max bar (operativo) | `#EF4444` | día / cliente con mayor valor |
| Heatmap inRange | `#CF2417` → `#FFEB3B` → `#0FD614` | bajo → medio → alto |
| Datalabel sobre yellow | `#111111` | `insideBottom` / `inside` pie |
| Datalabel heatmap | `#111` bold 11px | texto en celda |
| Datalabel grouped | `#ccc` 10px | encima de barra `$K` |
| Tooltip bg | `rgba(26,26,26,0.95)` | |
| Tooltip border | `rgba(253,212,2,0.3)` | |
| Tooltip text | `#ffffff` | |

### 5.1 Excepciones de dominio (no usar en Finances / KPI)

| Módulo | Colores | Motivo |
|--------|---------|--------|
| Transport LTL / FTL | `#2F6FED` / `#FF8A3D` | modos de servicio, no marca Quick |
| Transport extra líneas | `#00C2A8`, `#A78BFA`, `#F472B6`, `#34D399` | paleta de reps |
| Warehouse status | pink / orange / yellow / purple / cyan (ver `operationalArrivalChartColors.ts`) | estados operativos |
| Warehouse picking | `#FDD402` start, `#38bdf8` finish | |

Charts nuevos de Finances / Inbound / Outbound: **solo** `QCT_COLORS` + silver forecast + red max-bar. No azul/naranja de Transport.

### 5.2 Fondo y ejes (`ECHART_BASE`)

```
backgroundColor: transparent
grid: left 48, right 48, top 40, bottom 32, containLabel: true
fontFamily: Inter (tema qct) / inherit (ECHART_BASE)
```

Eje Y nombre: gray `#B8B8B8`, Title Case corto (`USD`, `%`, `Orders`, `Count`).  
`axisTick.alignWithLabel: true` en category X de Finances.  
Leyenda: `bottom: 0` en Finances; `top: 0` en KPI (`legendStyle`). Scroll si hay muchos BDM (`legend.type: "scroll"`).

---

## 6. Tipos de gráfica (receta visual)

### 6.1 Bar vertical (un valor)

- Fill `#FDD402`; barra máxima `#EF4444` si hay “peak” operativo (weekday, top client). **No** pintar de rojo el máximo en Finances.
- `barWidth: "52%"` en combo Finances; `barMaxWidth` 28–36 en Transport.
- Datalabel `insideBottom`, `verticalAlign: bottom`, Inter 10–13px, color `#111111`.
- Ocultar labels si hay más de 31 barras (`volumeTrendOption`).
- X labels: rotar 45° solo si hay overlap (pallets daily >14, commercial >12 periodos).

### 6.2 Combo bar + line (2 yAxis) — canónico Finances

| Serie | Tipo | Color | Label | Eje |
|-------|------|-------|-------|-----|
| Invoiced / WON count / Total Orders | bar | yellow (forecast silver) | `$K`/`count` negro, insideBottom | 0 (USD / Count / Orders) |
| Trend | line dashed | blanco, `symbolSize` 4 | ninguno | 0 |
| Compliance % / Invoice value / On Time % | line | `#A9FD02`, `symbolSize` 8 (KPI) | `%` o `$` verde o blanco, **top** | 1 |

Y Axis 1 de %: `min: 0`, `max: 100` (on-time) o `120` (compliance forecast).  
Tooltip: `trigger: "axis"`. En YTD monthly **ocultar** la serie dummy “Closing forecast” del tooltip (el fill ya es silver).  
`barGap: "-100%"` solo para overlay Expected (brown 55% opacity) detrás de Received (yellow).

### 6.3 Bar agrupado (BDM / LTL-FTL)

- Un color por serie (backend o paleta de dominio).
- Labels `{c}K` arriba, `#ccc`, 10px. New customers: segunda línea `{n} cust.`
- Leyenda scroll abajo (Finances) o top-right (Transport).
- Grid extra bottom ~56px para la leyenda.

### 6.4 Heatmap (BL × mes)

- `visualMap` horizontal, `bottom: 4`, `calculable: false`, `itemWidth` 14 / `itemHeight` 120.
- Texto visualMap `#ccc` 10px.
- Celda: `amount (pct%)` o solo amount; tooltip: `BL` + mes + `$amount` + `Budget compliance: n.n%`.
- `emphasis.itemStyle.shadowBlur: 6`.
- Grid `left: 100` (labels BL), `bottom: 88` (visualMap).
- Mes actual puede ser closing forecast (copy en subtitle del `ChartCard`).

### 6.5 Pie / donut

- `radius: ["40%", "70%"]`, `center: ["62%", "50%"]` (hueco para leyenda vertical a la izquierda).
- Leyenda `orient: "vertical"`, `left: 8`, `top: "middle"`.
- Label **inside**: count + `%` 1 decimal, `#111111`, weight 600, 10px; `labelLine: false`.
- `borderRadius: 4`, `borderColor: #1a1a1a`, `borderWidth: 2`.
- Tooltip `trigger: "item"` `{b}: {c} ({d}%)`.

### 6.6 Line / area

- Grosor 2. Transport: `smooth: true`; Commercial deals: `smooth: false`, `symbol: circle` 8px.
- Area (cumulative USD): fill `rgba(253,212,2,0.12)`, stroke yellow.
- Eje dinero: `$1.2M` / `$12k` (Transport `moneyAxis`).

### 6.7 Horizontal bar (top 10)

- Grid `left: 120` (nombres).
- Orders yellow (max red) + Items brown.
- Label `insideRight`: negro en yellow, **blanco** en brown.

### 6.8 Stacked + bubble (Warehouse)

- Shell **propio** (no `ChartCard`): `rounded-2xl`, fondo `#151821` / `#1c2030`. Título Outfit UPPERCASE blanco (`h3`) — excepción Warehouse, no copiar a Finances.
- Stacked: `stack: "total"`, `borderRadius: 10`, `borderWidth: 4`, `borderColor: #151821` (bloques separados).
- Bubble: `scatter`, `symbolSize` 14–56 según count; empty vía `graphic` text `#888888` 13px.
- Usa `EChart` directo (sin `LazyEChart` / PNG de `ChartCard`).

---

## 7. Tipografía dentro del canvas

| Elemento | Font | Size | Color |
|----------|------|------|-------|
| Título ChartCard | Inter | 14px (`text-sm`) | blanco |
| Subtítulo ChartCard | Inter | 12px (`text-xs`) | `#888888` |
| Eje / leyenda | Inter | default ECharts | `#B8B8B8` |
| Datalabel barra yellow | Inter | 10px KPI / 13px Finances combo | `#111111` |
| Datalabel línea % | Inter | 10–11px | green o blanco |
| Heatmap celda | Inter **bold** | 11px | `#111` |
| Empty ChartCard | Inter | 14px / 12px | blanco / gray |
| Empty Warehouse graphic | — | 13px | `#888888` |

Números: `en-US`. Dinero en eje/label compacto `$12K` / `$3M` (sin decimales en Finances combo). % en heatmap `toFixed(1)`; on-time `formatPct`.

---

## 8. Hover, énfasis y motion

| Superficie | Comportamiento |
|------------|----------------|
| `ChartCard` marco | sin hover de color |
| Botón PNG | border yellow/30 + texto blanco |
| Empty Reset | `hover:bg-quick-yellow/10` |
| Barra / línea (ECharts) | tooltip `axis` o `item`; heatmap `shadowBlur: 6` |
| Warehouse bubble | `emphasis.scale: 1.15`, `focus: "series"` |
| Animación | 280ms si ≤24 puntos; si no, `animation: false` (filtros no “saltan”) |
| Refetch página | el bloque de datos baja a `opacity: 0.85` (page-ui) |

No `active:scale` en el card. No glow amarillo en series.

---

## 9. Inventario

### 9.1 Finances — referencia canónica

| ChartCard title | Subtitle | Option | Tipo | Height | PNG | Skeleton |
|-----------------|----------|--------|------|--------|-----|----------|
| `Total Invoiced by Month` | `YTD monthly totals with compliance overlay` | `ytdMonthlyTotalOption` | combo | 380 | `finance-ytd-monthly` | combo |
| `Invoiced by Business Line` | heatmap BL × mes; mes actual = closing forecast | `ytdBlHeatmapOption` | heatmap | 360 | `finance-ytd-heatmap` | bar |
| `Commercial Performance YTD` | `Sales by BDM and month ($K)` | `bdmGroupedBarOption` | grouped bar | 380 | `finance-commercial-ytd` | bar |
| `New Customers YTD` | `New sales by BDM and month ($K)` | `bdmGroupedBarOption` + counts | grouped bar | 380 | `finance-newcustomer-ytd` | bar |
| `WON Quotes History` | `Monthly WON count and invoice value (YTD)` | `quotesWonHistoryOption` | combo | 380 | `finance-quotes-won` | combo |

Ejes Y: `USD`, `%`, `Commercial sales ($K)`, `New sales ($K)`, `Count`.  
Leyendas: `Invoiced`, `Trend`, `Compliance %`, `WON count`, `Invoice value`.  
Empty: `No YTD monthly data for this period.` / `No BL heatmap data.` / `No WON quotes history.`

### 9.2 Inbound

| Title | Subtitle | Option | Tipo |
|-------|----------|--------|------|
| `Orders On Time` | `Monthly on-time performance` | `ordersOnTimeOption` | combo (skeleton `line`) |
| `Expected vs Received` | `Monthly quantity expected and received` | `expectedReceivedOption` | overlap bars |

PNG: `inbound-orders-on-time`, `inbound-expected-vs-received`. Height 360.

### 9.3 Outbound — inventario (`/platform/customer-kpi/outbound`)

Referencia operativa de **Analytics Charts**. Solo se monta **1 tab** a la vez (`CHART_SECTIONS`). Implementación: `OutboundDashboard.tsx` + `web/src/components/kpi/charts/options.ts`.

#### Tabs de sección (no son charts)

Debajo de `KpiSectionTitle` **Analytics Charts** (Outfit UPPERCASE `#FDD402`).

| Estado | Caja | Font | Color |
|--------|------|------|-------|
| Inactivo | `rounded-lg px-4 py-2` + `border-white/10` | Inter `text-sm` **semibold** Title Case | `#888888`; hover `bg-white/5` |
| Activo | mismo padding, **sin** borde | igual | `bg-quick-yellow` `#FDD402` + texto `#0A0A0A` |

Orden: Monthly · Channel & Volume · Volume Trends · Weekday · **Volume Pallets** (solo BENECASA) · Top 10 (solo LANDERS).

#### Pills internas (métrica / granularidad)

Dentro de Volume Trends y Volume Pallets, **encima** del canvas (`mb-3 flex gap-2`):

| Estado | Caja | Font | Color |
|--------|------|------|-------|
| Inactivo | `rounded-md px-3 py-1` + `border-white/10` | Inter `text-xs` **semibold UPPERCASE** | `#888888` |
| Activo | mismo | igual | `bg-quick-yellow` + texto `#0A0A0A` |

Volume Trends: `UNITS` / `ORDERS` / `LINES` (default UNITS).  
Volume Pallets: `DAILY` / `MONTHLY` (default DAILY).

#### Inventario ChartCard

| Title (`h4` Inter 14px semibold blanco Title Case) | Subtitle (Inter 12px `#888888`) | Option | Tipo | Height card / chart | PNG | Skeleton |
|----------------------------------------------------|----------------------------------|--------|------|---------------------|-----|----------|
| `Monthly Despatched Orders & On-Time %` | — | `monthlyDespatchedOption` | combo bar+line | 360 / 360 | `outbound-monthly-despatched` | combo |
| `Despatched Orders by Channel` | — | `channelPieOption` | donut | 360 / 360 | `outbound-channel-pie` | pie |
| `Outbound Volume Trends` | `Despatched volume by month` | `volumeTrendOption` | bar vertical | 360 / 320 | `outbound-volume-trends` | bar |
| `Created by Weekday` | — | `weekdayBarOption` | bar vertical | 300 / 280 | `outbound-created-weekday` | bar |
| `Despatched by Weekday` | — | `weekdayBarOption` | bar vertical | 300 / 280 | `outbound-despatched-weekday` | bar |
| `Outbound Volume Pallets` | `Despatched pallets by day` o `… by month` | `volumeTrendOption` | bar vertical | 360 / 320 | `outbound-volume-pallets` | bar |
| `Top 10 Clients` | — | `top10BarOption` | bar horizontal | 360 / 360 | `outbound-top-clients` | bar |

Weekday: grid `gap-4 lg:grid-cols-2` (dos ChartCard). Empty: `text-sm` blanco + hint `text-xs` gray + **Reset filters**.

#### Receta de color / font en canvas (Outbound)

| Serie | Color | Datalabel |
|-------|-------|-----------|
| Barras primarias (despatched, volume, weekday, pallets, top orders) | `#FDD402` | Inter **10px** `#111111` `insideBottom` |
| Pico (max weekday / volume / pallets / top orders) | `#EF4444` | igual, negro |
| Línea On Time % | `#A9FD02`, width 2, `symbolSize` 8, border green 2px | Inter **11px** blanco `top` `formatPct` |
| Overlay / Items (top 10) | brown `#473B01` | `insideRight` **blanco** |
| Ejes / leyenda | `#B8B8B8` | Inter inherit; nombres `Orders`, `On Time %`, `Pallets` |
| Grid | `rgba(255,255,255,0.08)` **dashed** | |
| Tooltip | bg `rgba(26,26,26,0.95)`, border yellow/30, texto blanco | |
| Título ECharts interno | solo `volumeTrendOption` (`Units` / `Orders` / `Lines` / `Pallets`) Inter 13px blanco | no duplicar en charts nuevos |

Pie: radio `40%–70%`, centro `62%/50%`, label inside count+`n.n%` negro 10px weight 600.  
Pallets daily >14 puntos: X labels rotados 45°. >31 barras: ocultar datalabels.

Empty messages (EN): `No monthly despatch data for selected filters.` / `No channel breakdown…` / `No volume trend data…` / `No weekday … data.` / `No pallet volume data…` / `No client ranking…`.

Datos: API `build_outbound_charts`; el frontend **no** recalcula pallets ni highlights (viene `highlight: true`).

Para **otra página** con tabs de charts: copiar pills §9.3 + un solo `LazyEChart` montado + `QCT_COLORS`. Detalle de negocio: [outbound.md](../modules/outbound.md) §11 / §17.

### 9.4 Transport

| Title (i18n EN) | Option | Tipo |
|-----------------|--------|------|
| `# Services per month — LTL vs FTL` | `monthlyServicesOption` | grouped bar LTL/FTL |
| ranking trend | `repTrendOption` | multi-line |
| new clients | `newClientsOption` | bar yellow |
| cumulative | `clientCumulativeOption` | area yellow |

### 9.5 Commercial

| Title (i18n EN) | Option | Tipo |
|-----------------|--------|------|
| `Deals Created` | `dealsCreatedComboOption` (Summary/Detail) | combo: barras created + % target en label + línea `% Won` |
| `Gestión Comercial Mensual` | `monthlyManagementOption` | líneas creados/cerrados + target 20; filtro por comercial |

Barras `#FDD402` (count + `%` target en datalabel) + línea `% Won` `#A9FD02`. Ejes alineados target↔100%. Height 380.

### 9.6 Warehouse

Order arrival + picking hourly: stacked + bubble. No `ChartCard`. Ver [Warehouse.md](../modules/Warehouse.md).

---

## 10. Receta — otra página

1. Citar [graphs-ui.md](graphs-ui.md). Chrome: [page-ui.md](page-ui.md).
2. `ChartCard` con `title` Title Case blanco, `subtitle` gray, `height` 360–380, `exportFilename` kebab.
3. `LazyEChart` + `skeletonVariant` correcto. Máx. 1–2 charts montados (tabs si hay más).
4. Options: `QCT_COLORS` + `ECHART_BASE` / `axisStyle` / `tooltipStyle` / `legendStyle`.
5. Título **solo** en `ChartCard`. Datalabels negros sobre yellow; líneas % en green.
6. Combo: bar yellow + line green + (opcional) trend blanca dashed. Heatmap: visualMap rojo→amarillo→verde.
7. Empty vía props de `ChartCard`, no un `title` ECharts vacío.
8. Datos: el API envía series; el frontend no recalcula montos ni el color de ranking (salvo max-bar operativo `#EF4444`).

---

## 11. Prohibido

- Chart.js / Recharts / SVG ad hoc para KPIs de dashboard.
- `import echarts from "echarts"` full (romper tree-shake).
- Título ECharts duplicado + `ChartCard` en charts **nuevos**.
- `h4` del chart en yellow o UPPERCASE.
- Heatmap sin `visualMap` o con paleta azul.
- Datalabel blanco sobre barra yellow (ilegible).
- Montar 4+ `LazyEChart` a la vez en la misma vista.
- Animar datasets >24 puntos.
- Colores LTL/FTL o status Warehouse en Finances / Inbound.
- Export PNG con fondo blanco o transparente.
- Copiar `echartsCore.ts` a otro módulo: **importar**.

---

## 12. Relación con otros docs

| Doc | Relación |
|-----|----------|
| [page-ui.md](page-ui.md) | Chrome `h4` / empty; apunta aquí para tipos y series |
| [cards-ui.md](cards-ui.md) | KPI cards encima o debajo del chart |
| [tables-ui.md](tables-ui.md) | Tablas lazy bajo el mismo `h2` de sección |
| [kpi-enterprise-phase1-ui-backend.md](kpi-enterprise-phase1-ui-backend.md) | Tree-shake, ChartCard, tema `qct` |
| [kpi-enterprise-phase2-ui.md](kpi-enterprise-phase2-ui.md) | Skeletons, PNG |
| [Finances.md](../modules/Finances.md) | Payload SSE `charts` |
| [enterprise-module-standards-ui-api.md](enterprise-module-standards-ui-api.md) | Fase B: charts + este look |

**Referencia canónica Finances:** `ytdMonthlyTotalOption` + `ChartCard` `Total Invoiced by Month` en `FinancesDashboard.tsx`.  
**Referencia canónica operativa:** tabs Analytics Charts + `volumeTrendOption` / `monthlyDespatchedOption` en `OutboundDashboard.tsx`.
