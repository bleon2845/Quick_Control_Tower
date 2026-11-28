# Inventario de cálculos de negocio en el frontend

Paso 1 de la migración de cálculos al backend. Solo análisis: no cambia código, migraciones ni datos.

Fecha de revisión: 2026-11-27. Alcance: `web/src/features/`, `web/src/shared/` y `web/src/app/platform/`. Los umbrales que viven en `web/src/lib/` se incluyen cuando una pantalla de `features/` los usa para pintar un estado.

Las respuestas a las preguntas de este inventario están en la sección 6. Una fila «decidida» es la regla a implementar. Una fila «pendiente» es la recomendación, y no se implementa hasta que el área nombrada la confirme.

Criterio de destino, según `docs/architecture/target-architecture.md` §8.2 y §10:

- El dashboard no calcula negocio y no lee `raw`.
- Flujo: fuente externa → `raw` → `staging` → `analytics` → API (read model) → dashboard.
- **analytics:** agregado estable por día, mes, cliente o línea.
- **API:** depende del filtro, de una configuración o de una regla que puede cambiar. Vive en `qct/modules/<modulo>/infrastructure/read_models/`.
- **mixto:** el agregado queda en `analytics` y la API aplica filtro o regla.
- **frontend:** solo formato. En este inventario no quedó ningún cálculo de negocio con ese destino.

Referencia de camino completo: `qct/pipelines/mintsoft_asn_open/`, `scripts/113`–`115` y `qct/modules/warehouse/`.

Los ejemplos numéricos de este documento son inventados.

## 1. Resumen

| Módulo | Cálculos |
|---|---:|
| Finance | 11 |
| Commercial | 7 |
| Customer KPIs | 5 |
| Transportation | 8 |
| Warehouse | 8 |
| Rates | 1 |
| Otros (ETL) | 1 |
| **Total** | **41** |

| Destino | Cálculos |
|---|---:|
| API (read model o caso de uso) | 30 |
| Mixto (`analytics` + API) | 5 |
| Analytics | 6 |
| Frontend | 0 |

**Duplicados con fórmula distinta aún sin oficial: 3.** Son las filas de la sección 3 cuyo oficial sigue en «Pendiente»: cumplimiento de presupuesto, total del pipeline e In Full. Las demás filas de esa sección ya tienen fórmula oficial.

**Datos que hoy no existen: 0.** Cada cálculo usa filas que la API ya lee (`quickbooks_customer_bl_analytics`, presupuesto y P&L del análisis de finanzas, `finance_general_tariff_item`, `bigin_deal_analytics`, `bi_smart_services_report_all`, `kpi_in_full_novedad` más despachos, `warehouse_location`, `warehouse_storage_location`, cortes horarios de operational overview, corridas de EasyPost, ejecuciones de ETL). Ningún módulo necesita un pipeline nuevo para empezar por el backend. Sí hacen falta vistas o read models: el dato está, el agregado oficial no.

Revisado y dejado fuera del inventario, porque es formato, escala de eje o un color que ya llega decidido:

- Moneda abreviada, porcentajes con un decimal, fechas y zona de presentación (`compactUsd`, `ratioPct` de 0–1 a texto, `formatPct`, `avgGrowthLabel`).
- `accentToStatus`: traduce un color hex que la API ya envió.
- Escalas de eje, anchos de barra y highlights de Operational Overview que llegan como flags (`highlightWaitingTime` y el resto).
- Orden y paginación.
- El formulario público de cotización valida importes; no muestra un margen ni un total calculado.
- `quantityReceivedPctAccent` (95 / 90) no está conectado a ninguna pantalla. Queda en preguntas abiertas.

## 2. Tablas por módulo

Columnas: ID, pantalla, archivo:línea, indicador, fórmula, entrada, depende de, backend, riesgo, destino, datos, prueba, esfuerzo.

### Finance

Rutas: `/platform/finances/dashboard`, `/platform/finances/billing`.

Paso 2, 2026-11-27. Las reglas viven en `qct/modules/finance/` y la pantalla lee el campo nuevo. FIN-03 y FIN-04 no se tocaron.

| ID | Estado |
|---|---|
| FIN-01 | Migrado |
| FIN-02 | Migrado |
| FIN-03 | Pendiente de Finanzas |
| FIN-04 | Pendiente de Finanzas |
| FIN-05 | Migrado |
| FIN-06 | Migrado |
| FIN-07 | Migrado |
| FIN-08 | Migrado |
| FIN-09 | Migrado |
| FIN-10 | Migrado |
| FIN-11 | Migrado |

Diferencias visibles frente a hoy:

- Tarjeta «Avg. growth» en cero: deja el amarillo y pasa a neutro.
- Heatmap de clientes en cero: deja la banda 0–10 y pasa a neutro. Un crecimiento entre 0 y 10 pasa a positivo. Por debajo de 0 y desde 10 el sentido del color se mantiene.
- Tablas de crecimiento: el cero pasa de amarillo a neutro, igual que en la tarjeta. El color sale del estado de la API.
- La recta YTD y la de cotizaciones WON dejan fuera el mes calendario en curso. El punto se sigue dibujando. Un mes ya cerrado, aunque sea el último de la serie, entra en la pendiente. Con menos de dos meses cerrados la recta queda vacía; antes un solo punto se repetía.
- El sparkline de pallets de menos de seis meses ya no empieza en cero.
- La fila Total, el conteo de alertas, el costo mensual del tarifario y el porcentaje de variación no cambian de número.
- Un snapshot viejo no trae los estados nuevos. La pantalla los deja vacíos y no los recalcula.
- FIN-10: el cero de la variación sigue siendo positivo. No usa la regla del crecimiento.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FIN-01 | Dashboard, heatmap de clientes por cantidad de líneas | `web/src/features/finance/charts/options.ts:343` | Total de clientes y crecimiento MoM de esa fila | Si no viene una fila `Total`: suma de columnas. Crecimiento `(actual - anterior) / anterior * 100`. Si el anterior es 0, el resultado es 0 solo cuando el actual también es 0; si no, vacío. | `GET /finance/charts` y el stream de finanzas. Campos `customerBlHeatmap.values` y `growthPctValues`. Origen: `quickbooks_customer_bl_analytics` vía `build_customer_bl_count_heatmap`. | Año y mes del filtro. | `services/finance_customer_summary.py:355`. La fórmula coincide. El cliente solo recalcula si falta la fila Total. | Alto | API. Quitar el respaldo del cliente: el total ya es parte del read model. | Existen | Mismo año y mes: la fila Total del heatmap igual a la suma de las filas y al MoM del servicio. | S |
| FIN-02 | Dashboard, historial de cotizaciones WON | `web/src/features/finance/charts/options.ts:472` | Tendencia de conteo WON | Recta de mínimos cuadrados sobre todos los meses, incluido el mes en curso. | `GET /finance/charts`, `quotesWonHistory.quoteCount`. Origen: historial QuickApp en `build_quotes_won_monthly_history`. | Ningún filtro de periodo: es la serie completa. | El conteo mensual sí está. La recta no. La misma recta, para facturación YTD, está en `api/app/services/finance/charts_service.py:101` e incluye todos los puntos. | Medio | Analytics. Serie mensual estable; la recta se puede guardar con el snapshot. | Existen | Misma serie de conteos: la recta del cliente igual a `_linear_trend`. | M |
| FIN-03 | Dashboard, tarjeta TOTAL de cumplimiento | `web/src/features/finance/model/format.ts:31`, uso en `FinancesDashboard.tsx:271` | Estado del cumplimiento acumulado vs presupuesto | `>= 100` verde, `>= 80` amarillo, si no rojo. Vacío: amarillo. | `GET /finance/summary`, `ytdTotal.budgetCompliancePct`. El porcentaje lo calcula `finance_compliance_history`. | Año y mes. | El porcentaje está en el backend. El color de las tarjetas por línea es otro: `card_ranking_colors` pinta solo al mayor de verde y al menor de rojo (`finance_newcustomer_gauges.py:133`). No coincide con 100/80. | Alto | API. Una sola regla de estado, junto al porcentaje. | Existen | Un cumplimiento de 90 y otro de 105 deben caer en el estado que se acuerde, igual en tarjeta, tabla y heatmap. | S |
| FIN-04 | Tablas de cumplimiento y heatmap YTD por línea | `web/src/lib/financeTableFormat.ts:21` y `web/src/features/finance/charts/options.ts:245` | Estado de la celda de cumplimiento | `< 90` rojo, `< 98` neutro, `>= 98` verde. El heatmap Cabina usa las mismas bandas (`heatmapByCompliance`). | Celdas ya formateadas de las tablas de `GET /finance/tables` y `ytdBlHeatmap.pctValues` de `GET /finance/charts`. | Año, mes y vista resumen/clientes del heatmap. | El porcentaje está. Estas bandas no están en el backend. | Alto | API. El read model devuelve el estado, no solo el porcentaje. | Existen | La misma celda de 92 no puede ser amarilla en la tarjeta y neutra en la tabla. | S |
| FIN-05 | Tablas con columnas de crecimiento | `web/src/lib/financeTableFormat.ts:39` | Estado del crecimiento MoM | `< 0` rojo, `> 0` verde, `0` neutro. | Texto de columnas `Δ%`, `Avg Growth %` o cuyo nombre contiene `GROWTH`. | Columnas que arma el análisis. | El `Δ%` se calcula en `finance_customer_summary._month_growth_pct` y en el YTD comercial. El color no. | Medio | API. | Existen | Un `Δ%` de 0 y uno de 3 deben usar la banda acordada. | S |
| FIN-06 | Tarjetas, línea "Avg. growth" | `web/src/features/finance/model/format.ts:82` | Estado del crecimiento promedio | `> 0` verde, `< 0` rojo, `0` amarillo. | `avgGrowthPct` de `GET /finance/summary`. | Año y mes. | El promedio está en `finance_compliance_history` (`avg_growth_pct`). El color no. Difiere de FIN-05 en el cero. | Medio | API. Misma regla que FIN-05, cuando se decida. | Existen | Crecimiento 0: un solo estado en tarjeta y tabla. | S |
| FIN-07 | Heatmap de clientes | `web/src/features/finance/charts/options.ts:252` | Banda de color del crecimiento | `< 0` rojo, `0–10` neutro, `>= 10` verde. | `growthPctValues` del heatmap de clientes. | Año y mes. | El porcentaje está. La banda de 10 no. | Medio | API. | Existen | Un crecimiento de 4 no puede ser verde en la tabla y neutro en el heatmap. | S |
| FIN-08 | Dashboard, contador de alertas | `web/src/features/finance/components/FinancesDashboard.tsx:128` | Cuántas alertas hay | Suma de filas: revisión pendiente + BDM faltante + ingreso negativo. | Metadatos de las tres tablas del stream / `GET /finance/tables`. | Año, mes y cliente de almacén si aplica. | Cada conteo está en el backend. La suma no. | Medio | API. Un campo `alertCount`. | Existen | Los tres conteos de ejemplo 2, 0 y 1 deben verse como 3. | S |
| FIN-09 | Billing, tarjeta del mes del tarifario | `web/src/features/finance/components/BillingTariffSummary.tsx:145` | Costo del mes por concepto | Suma, concepto por concepto, del costo de las tarjetas semanales. Si ninguna semana trae monto, vacío. | `GET /finance/general-tariff`. Tabla `finance_general_tariff_item` más cantidades semanales. `_cards_for_week` suma dentro de la semana, no entre semanas. | Año, mes y cliente. | No existe la tarjeta mensual. | Alto | Mixto. La semana queda en `analytics`; la suma del mes elegido la hace el read model. | Existen | Un concepto de 10 en la semana 1 y 15 en la semana 2 debe verse como 25 en la tarjeta del mes. | M |
| FIN-10 | Billing de almacén, variación vs mes anterior | `web/src/features/finance/components/WarehouseBillingBlock.tsx:196` | Estado de la variación de pallets | `>= 0` positivo, `< 0` negativo. El porcentaje ya viene calculado. | `GET /finance/warehouse-billing`, `receivingChangePct`, `storageChangePct`, `outboundChangePct`. | Año, mes y cliente de almacén. | El porcentaje está. El signo como estado no. | Bajo | API. Dudoso: es solo el signo de una cifra ya hecha. Se incluye porque pinta verde o rojo. | Existen | Variación −1 y +1 con el tono acordado. | S |
| FIN-11 | Sparkline de pallets | `web/src/features/finance/components/WarehouseBillingBlock.tsx:33` | Serie de los últimos 6 meses | Toma los últimos 6 puntos. Si hay menos, rellena con ceros por la izquierda. | `trend` o, si falta, `ytd` del billing de almacén. | Mes seleccionado. | La serie está. El relleno con cero no. | Bajo | API. Dudoso: el usuario no lee el cero, pero la curva sí lo dibuja como caída. | Existen | Una serie de 2 meses no debe ganar 4 ceros. | S |

### Commercial

Ruta: `/platform/commercial/dashboard`.

Paso 2, 2026-11-27. Las reglas viven en `qct/modules/commercial/` y la pantalla lee el campo nuevo. COM-05 no se tocó.

| ID | Estado |
|---|---|
| COM-01 | Migrado |
| COM-02 | Migrado |
| COM-03 | Migrado |
| COM-04 | Migrado |
| COM-05 | Pendiente de Comercial |
| COM-06 | Migrado |
| COM-07 | Migrado |

Diferencias visibles frente a hoy:

- La leyenda deja de decir «% Compliance». En resumen dice Team Compliance y en detalle Avg. Rep Compliance. Con meta 20 y comerciales en 10 y 20, el detalle sigue en 75. Con 30 deals y meta 80, el resumen sigue en 37.5.
- El % Won de cada mes de gestión sale de la API. 0/10 en enero y 10/10 en febrero siguen en 0 y 100. El 50 del año deja la etiqueta «conv.» y pasa a «Annual % Won».
- Priority Work se ve igual en 74, 75 y 90. El color sale del nombre `low`, `mid` o `high`. La escala se decide una vez por columna, como antes.
- Las metas se ven igual mientras la API mande 80 y 20. Si no vienen, la línea no se dibuja.
- El % Won de deals creados y el % de deals del pipeline no cambian de número. Si el campo falta, la línea, la celda y el CSV quedan vacíos.
- El total del pipeline no cambia, incluido el respaldo que omite perdidos.
- Una respuesta vieja de Redis no trae los campos nuevos. La pantalla los deja vacíos y no los recalcula.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| COM-01 | Deals creados, modo detalle | `web/src/features/commercial/charts/options.ts:238` | % Compliance | Promedio de todos los comerciales de la serie, incluidos los que tienen 0: `deals del comercial / meta por comercial * 100`. Meta por defecto 20. | `GET /commercial/charts`, `openDealsCreated.series`. Origen `bigin_deal_analytics`. | Año, mes, día y el interruptor resumen/detalle. | En resumen el backend manda `compliancePct = total / meta del equipo` (`charts_service.py:87`, meta 80). El modo detalle no usa ese campo: la fórmula es otra. | Alto | API. El modo es un parámetro del caso de uso. | Existen | Con meta 20, dos comerciales en 10 y 20 deals: el detalle debe dar 75, no el cumplimiento del equipo. | M |
| COM-02 | Deals creados, % Won | `web/src/features/commercial/charts/options.ts:230` | % Won del periodo | Si falta `wonPct`: `won / creados * 100`, un decimal. Si no hay creados, 0. | Los mismos arreglos `wonDeals` y `totalDeals`. | Calendario de creación y, para ganados, fecha de cierre. | `charts_service.py:104` ya lo envía y la fórmula coincide. El cliente es un respaldo. | Alto | API. No recalcular en el gráfico. | Existen | Un mes de 4 ganados sobre 10 creados = 40.0 en API y en gráfico. | S |
| COM-03 | Gestión mensual por comercial | `web/src/features/commercial/charts/options.ts:553` | % Won de cada mes | `cerrados del mes / creados del mes * 100`, un decimal. | `GET /commercial/charts`, `monthlyManagement.owners[].created` y `closed`. | Año. El backend arma esta serie con mes y día en "Todos". Meta dibujada: 20. | `build_monthly_gestion_by_owner` manda `conversionPct` del año (`cerrados del año / creados del año`), no la serie mensual. | Alto | Mixto. Conteos mensuales por comercial en `analytics`; el porcentaje del filtro, en el read model. | Existen | Un comercial con 0/10 en enero y 10/10 en febrero no debe mostrar 50 en ambos meses. | M |
| COM-04 | Tabla Pipeline por comercial, columna % deals | `web/src/features/commercial/components/PipelineByCommercialTablePanel.tsx:138` | % de deals ganados | Si falta `dealsConversionPct`: `ganados / total * 100`, un decimal. También en el CSV. | `GET /commercial/tables`. | Filtros del bloque abierto y cerrado. | `commercial_kpi_matrix.py:459`. Fórmula igual. Respaldo. | Alto | API. | Existen | 3 ganados de 10 = 30.0 en tabla y en CSV. | S |
| COM-05 | Gráfico de pipeline, monto total | `web/src/features/commercial/charts/options.ts:32` | Monto total del comercial | `totalAmount`, si no `pipelineTotal`, si no `abierto + ganado`. No suma perdidos. | Filas de pipeline. | Filtros del dashboard. | El backend define `total_amount = abierto + ganado + perdido` (`commercial_kpi_matrix.py:450`). El respaldo del cliente omite perdidos. | Alto | API. El gráfico usa el total oficial y no un tercer campo. | Existen | Con perdido de 100, el total no puede bajar esos 100. | S |
| COM-06 | Priority Work, columna de probabilidad | `web/src/features/commercial/components/PriorityWorkTablePanel.tsx:53` | Estado de la probabilidad | Redondeada: `>= 90` verde, `>= 75` amarillo, `>= 50` rojo, si no sin color. | `GET /commercial/tables`, campo de probabilidad. `probability_as_percent_series` pasa de 0–1 a 0–100. | Filtro de probabilidad del bloque. | El porcentaje está. Las bandas no. | Medio | API. | Existen | 74 rojo, 75 amarillo, 90 verde, con la escala 0–100. | S |
| COM-07 | Metas dibujadas si el API no las manda | `web/src/features/commercial/charts/options.ts:219` | Meta del equipo y meta por comercial | `chart.target ?? 80` y `chart.targetPerOwner ?? 20`. Esas metas entran en COM-01 y en la línea del gráfico. | `openDealsCreated.target`. Hoy el backend las envía (`DEALS_CREATED_TARGET_TOTAL` / `PER_OWNER`). | Ninguno, salvo que el campo venga vacío. | Las constantes están en el backend. El `??` del cliente puede divergir si alguien cambia solo un lado. | Medio | API. El cliente no tiene un número de meta propio. | Existen | Si el API manda 80 y 20, el gráfico no usa otro valor. | S |

### Customer KPIs

Rutas: `/platform/customer-kpi/inbound`, `/platform/customer-kpi/outbound`. Settings no calcula; guarda novedades de on-time e in-full. No tiene bandas: el estado usa 95 y 99.

Paso 2, 2026-11-27. Las reglas viven en `qct/modules/warehouse/` y la pantalla lee el campo nuevo. KPI-03 no se tocó. `quantityReceivedPctAccent` sigue sin conectar.

| ID | Estado |
|---|---|
| KPI-01 | Migrado |
| KPI-02 | Migrado |
| KPI-03 | Pendiente de Operaciones |
| KPI-04 | Migrado |
| KPI-05 | Migrado |

Diferencias visibles frente a hoy:

- Un on-time, in-full o atraso vacío deja de pintarse rojo.
- 94.9 sigue rojo, 95 amarillo y 99 verde. No hay bandas por cliente hasta la tabla propuesta.
- Un atraso de 6 se pinta igual que un on-time de 94.
- «OVER PICK» entra en sobrante. La tarjeta ya no usa su propia lista de textos.
- La torta sale de la API. Con los filtros en All, 1 y 3 pedidos siguen en 25.0 y 75.0.
- El gráfico mensual de In Full no cambia.
- Una respuesta vieja no trae los estados. La tarjeta queda sin color y no recalcula.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KPI-01 | Tarjetas on time e in full, inbound y outbound | `web/src/lib/kpiFormat.ts:19` | Estado del cumplimiento | `< 95` rojo, `>= 99` verde, entre ambos amarillo. Vacío o no numérico: rojo. | Porcentajes del summary: `on_time_pct`, `on_time_net_pct`, `in_full_pct`, `in_full_net_pct`. `GET /kpi/inbound/summary` y `GET /kpi/outbound/summary` (también el stream). | Cliente, año, mes y la variante neta si existe. | El porcentaje está en los servicios de KPI. Estas bandas no. No leen la configuración de `/platform/customer-kpi/settings`. | Alto | API. El estado sale de la regla vigente del cliente, no de una constante de UI. | Existen | 94.9 rojo, 95 amarillo, 99 verde, para el mismo cliente. | S |
| KPI-02 | Tarjetas de atraso | `web/src/lib/kpiFormat.ts:26` | Estado del atraso | Aplica KPI-01 a `100 - late%`. Un atraso de 6 queda rojo; uno de 0.5 queda verde. | `late_pct`, `late_net_pct`. | Los mismos filtros. | El porcentaje está. La inversión no. | Alto | API. Misma regla que KPI-01. | Existen | Atraso 6 y on-time 94 deben contar la misma historia, si así se acuerda. | S |
| KPI-03 | Outbound, análisis In Full, serie mensual | `web/src/features/customer-kpi/components/InFullAnalysisSection.tsx:158` | Pedidos con novedad, por estado, e In Full % | Cuenta pedidos distintos `cliente::pedido`. In Full = `max(despachados - aprobados, 0) / despachados * 100`, un decimal. El denominador puede salir de la serie de despachos (`monthlyDespatched`) y no de `totalOrders` del análisis. | `GET /kpi/outbound/in-full/analysis` (`monthly`, `yearRows`) y la serie de despachos del dashboard. Tablas `kpi_in_full_novedad` y despachos. | Filtros de página y, en el cliente, tipo, responsable y estado. | `services/kpi_in_full_analysis.py:260` usa la misma resta. El denominador del API es el del propio análisis, no el del gráfico de despachos. Con filtros de sección el cliente reagrupa `yearRows`. | Alto | Mixto. Mensual sin filtro de sección en `analytics`; el porcentaje filtrado en el read model. | Existen | Mismo mes y cliente, filtros en "Todos": el % del gráfico igual al `inFullPct` del API. Con un responsable, igual a un recálculo de servidor. | L |
| KPI-04 | Tarjetas de faltante y sobrante | `web/src/features/customer-kpi/components/InFullAnalysisSection.tsx:61` y `:310` | Pedidos con faltante o sobrante, y su % | Clasifica el tipo por texto (`MISSING`, `SHORT`, `FALTANTE`, `EXCESS`, `OVERAGE`, `SOBRANTE`, o el texto exacto `OVER`). Cuenta pedidos distintos del subconjunto filtrado. `% = pedidos / totalOrders del API * 100`. | `yearRows` o `rows` del análisis. El total del denominador es el de la tarjeta que mandó el API. | Filtros de sección, además de los de la página. | `classify_issue_family` (`kpi_in_full.py:774`) también marca como sobrante todo texto que empieza por `OVER `. El cliente no. `_family_card` ya calcula órdenes y %. | Alto | API. El filtro de sección es parámetro, no un segundo pase en el navegador. | Existen | El tipo "OVER PICK" debe caer en la misma familia en tarjeta y en servidor. | M |
| KPI-05 | In Full, torta por responsable o por estado | `web/src/features/customer-kpi/components/InFullAnalysisSection.tsx:215` | Participación de pedidos | Pedidos distintos por nombre. `% = tamaño / pedidos del conjunto filtrado * 100`, un decimal. Ordena por pedidos. | Las mismas filas del análisis. | Tipo, responsable, estado y la vista elegida. | `_share_rows` en `kpi_in_full_analysis.py:167` hace el mismo conteo, pero la pantalla no lo usa: reagrupa en el cliente. | Medio | API. | Existen | Dos responsables con 1 y 3 pedidos: 25.0 y 75.0. | M |

### Transportation

Rutas: `/platform/brokerage/dashboard`, `/platform/brokerage/quotes`.

Paso 2, 2026-11-27. Las reglas viven en `qct/modules/transport/` y `qct/modules/quotes/`. La recta es la de `qct/shared/trend.py`, la misma que Finanzas. TRA-02 y TRA-03 no se tocaron.

| ID | Estado |
|---|---|
| TRA-01 | Migrado |
| TRA-02 | Pendiente de Finanzas o Transporte |
| TRA-03 | Pendiente de Finanzas o Transporte |
| TRA-04 | Migrado |
| TRA-05 | Migrado |
| TRA-06 | Migrado |
| TRA-07 | Migrado |
| TRA-08 | Migrado |

Diferencias visibles frente a hoy:

- La recta mensual ya no se redondea en el navegador.
- Una variación de 0 se pinta neutra. Antes la flecha salía verde.
- El embudo muestra creadas, respondidas, abiertas y canceladas. La tercera barra deja de ser solo ganadas.
- Si falta el total, la variación, el estado o el porcentaje, la celda queda vacía y no recalcula.
- El color de crecimiento sale de la API; el cero pasa a neutro.
- `bi_smart_services_report_all` no tiene columna de moneda. La decisión 16 sigue abierta.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TRA-01 | Panel resumen, tabla mes contra mes | `web/src/features/transport/components/TransportSummaryPanel.tsx:505` | Total por mes y variación | Suma las líneas del mes. Variación `(actual - anterior) / abs(anterior)`. Si el anterior es 0 o falta un lado, vacío. | `GET /brokerage/summary-panel`, `monthOverMonth`. Origen `bi_smart_services_report_all`. | Año, mes, línea, rep, BDM, cliente y la métrica ingresos / GP / servicios. | `_ratio` (`brokerage_summary_panel.py:157`) es la misma variación. El total de líneas de la tabla no viene armado. | Alto | Mixto. Serie mensual por línea en `analytics`; total y variación del filtro en el read model. | Existen | Dos líneas de 40 y 60, mes anterior 80: total 100 y variación 0.25. | M |
| TRA-02 | Panel resumen, columna de participación | `web/src/features/transport/components/TransportSummaryPanel.tsx:324` | Estado de la participación | `>= 0.25` verde, `>= 0.10` neutro, si no rojo. El share llega en 0–1. | `lines.rows[].share` del summary panel. | Los filtros del panel. | El share está. Las bandas no. | Medio | API. | Existen | Participación 0.09, 0.10 y 0.25 en los tres estados. | S |
| TRA-03 | Panel resumen, GP % | `web/src/features/transport/components/TransportSummaryPanel.tsx:388` y `:481` | Estado del margen | Si hay costo: `gpPct >= 0.15` verde, si no rojo. Sin costo no se pinta como margen. | `gpPct` 0–1. El backend lo calcula como GP / ingreso de lo que tiene costo y no está cancelado. | Filtros y si la línea tiene costo (QuickApp no). | El porcentaje está. El 15 % no. | Alto | API. | Existen | GP 0.149 rojo y 0.15 verde, solo donde `hasCost`. | S |
| TRA-04 | Gráfico de facturado mensual | `web/src/features/transport/charts/options.ts:342` | Tendencia | Mínimos cuadrados solo sobre meses cerrados. El último mes, si es parcial, no entra en la recta, pero sí se dibuja. | Serie mensual del summary o de charts. `partialLast`. | Mes en curso y la métrica ingresos o servicios. | No hay recta en transporte. Finanzas (`_linear_trend`) sí mete todos los puntos, incluido el mes abierto. | Medio | API. Depende de si el mes está abierto. | Existen | Con el último mes parcial, la pendiente no cambia al sumar ese mes. | M |
| TRA-05 | Gráfico Monthly Services, ingresos | `web/src/features/transport/charts/options.ts:58` | Ingreso del modo elegido | Suma el USD de las líneas visibles. `ALL` suma todas; un modo deja solo esa línea. | `GET /brokerage/charts`, `usdByLine` o los arreglos LTL/FTL. | Modo ALL / LTL / FTL / Dedicated / Transfer / Drayage, más filtros. | Las series por línea están. El total filtrado por el interruptor se hace en el gráfico. | Alto | Mixto. USD mensual por línea en `analytics`; la suma del modo en el read model. | Existen | ALL de 100+40 igual a 140; modo LTL igual a 100. | M |
| TRA-06 | Cotizaciones de flete del mes, participación | `web/src/features/transport/components/QuoteMonthSummary.tsx:60` | % de línea, estado o preparador | `conteo / total * 100`, un decimal. En venta, el total es `total_sale` o la suma de las ventas por línea. | `GET /brokerage/freight-quotes`, resumen del mes. | Mes, servicio y preparador elegidos. | Los conteos están. El porcentaje de la rebanada no. | Medio | API. | Existen | 2 de 8 cotizaciones = 25.0 %. | S |
| TRA-07 | Embudo de cotizaciones del mes | `web/src/features/transport/components/QuoteMonthSummary.tsx:69` y `:234` | Abiertas, respondidas y su % | Respondidas = ganadas + perdidas. Abiertas = el campo `open` si viene; si no, `total - (Won + Lost + Cancelled)`, nunca negativo. Canceladas salen del total y no entran en respondidas. | Conteos `by_status` del mismo resumen. | Mes. | Hay que confirmar si el API ya manda `open`. El cliente tiene una definición propia de cerrado. | Medio | API. Una sola definición de abierta, respondida y cancelada. | Existen | 10 creadas, 3 ganadas, 2 perdidas, 1 cancelada: respondidas 5, abiertas 4. | S |
| TRA-08 | Variación del panel y de la tabla MoM | `web/src/features/transport/components/TransportSummaryPanel.tsx:330` | Estado del crecimiento | `> 0` verde, `< 0` rojo, `0` neutro. Vacío sin color. | Variaciones que ya manda el panel y las que calcula TRA-01. | Los mismos filtros. | El número está. El color no. | Bajo | API. | Existen | Variación 0 en neutro, no en verde. | S |

### Warehouse

Rutas: `/platform/warehouse/storage`, `/platform/operational-overview`. Receiving (`/platform/warehouse/receiving`) muestra esperado, recibido y conteos que ya calcula el módulo `qct/modules/warehouse/` o el servicio de receiving. No se inventarió ahí una cifra nueva.

Operational Overview pinta peligro y prioridad con flags del API. Eso queda fuera.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WH-01 | Storage, tarjeta de ocupación | `web/src/features/warehouse/components/storage/WarehouseStoragePage.tsx:80` | % de ocupación | `ocupadas / ubicaciones del catálogo * 100`. | `GET /warehouse/locations` (`locationCount`) y `GET /warehouse/locations/occupancy` (`occupiedCount`). Tablas `warehouse_location` y `warehouse_storage_location`. | Ningún filtro de usuario. El ocupado solo cuenta códigos de rack. | `warehouse_storage_occupancy._pct` calcula el % por pasillo: ocupadas del pasillo / racks del pasillo. El denominador de la tarjeta es el catálogo entero. No es la misma cifra. | Medio | Analytics. Snapshot del día de `etl_date`, con un solo denominador. | Existen | Catálogo 100 y racks ocupados 40: acordar si la tarjeta es 40 % o el % solo de racks. | M |
| WH-02 | Storage, ubicaciones libres | `web/src/features/warehouse/components/storage/WarehouseStoragePage.tsx:79` | Libres | `max(catálogo - ocupadas, 0)`. | Los mismos dos conteos. | Ninguno. | No está como total de bodega. | Medio | Analytics. Junto a WH-01. | Existen | 100 y 40 → 60 libres. | S |
| WH-03 | Storage, ubicaciones con más de un SKU | `web/src/features/warehouse/components/storage/WarehouseStoragePage.tsx:143` | Ubicaciones multi-SKU | Cuenta slots cuyo conjunto de SKU tiene más de uno. | `occupancy.slots[].lines[].sku`. | Ninguno. | No existe este conteo. | Medio | Analytics. | Existen | Un slot con dos SKU cuenta 1; dos líneas del mismo SKU cuentan 0. | S |
| WH-04 | Storage, clientes y ranking | `web/src/features/storage-map/clients.ts:65`, uso en `WarehouseStoragePage.tsx:33` | Clientes distintos y ranking por ubicaciones | Ubicaciones distintas por cliente, ordenadas de mayor a menor. La tarjeta muestra cuántos clientes hay. | Líneas de `occupancy.slots`. | Ninguno. | El backend rankea por pasillo (`aisles[].clients`), no la bodega entera. El criterio (ubicaciones, no unidades) coincide dentro del pasillo. | Medio | Analytics. Un ranking de bodega por `etl_date`. | Existen | Dos pasillos con el mismo cliente no deben contarlo dos veces en la tarjeta. | M |
| WH-05 | Mapa, color de la ubicación | `web/src/features/storage-map/clients.ts:82` | Cliente dominante | El cliente con más unidades en esa ubicación. Empate: se queda el primero que llega al máximo. | `lines[].client` y `quantity` del slot. | Ninguno. | No está. El mapa lo usa para pintar. | Medio | Analytics. Atributo del slot en el snapshot. | Existen | 5 unidades de Alfa y 4 de Beta: la ubicación es de Alfa. | S |
| WH-06 | Overview horario, pico de la serie | `web/src/features/warehouse/components/overview/hourly/OperationalHourlyChart.tsx:58` | Hora pico | Máximo de la serie entre horas que no son futuras. Ignora ceros. | `GET /operational-overview/hourly`. | Día operativo y series que el usuario compara. | Las horas están en `operational_overview_hourly.py`. El pico no. | Bajo | API. Cambia durante el día; no es un mart mensual. | Existen | Horas 2, 9, 4: el pico es la de 9. | S |
| WH-07 | Tablero de prioridad, totales | `web/src/features/warehouse/components/overview/hourly/OperationalHourlyPriority.tsx:72` y `:216` | Pedidos y delta del corte, sumados entre clientes | Suma conteos. El delta es la suma de `syncDelta` solo si ninguno es nulo; si alguno falta, el total queda vacío. | `GET /operational-overview/hourly`, `priority` / board. | Corte horario actual. | Cada celda ya trae su delta (`operational_overview_hourly.py:384`). La fila "todos los clientes" se repite en la imagen del correo (`operational_overview_report_image.py:587`) con la misma regla. | Medio | API. Un solo total para pantalla y correo. | Existen | Dos clientes con delta 2 y 1 → 3. Si uno viene vacío, el total queda vacío. | M |
| WH-08 | Tarjeta de cliente en el tablero | `web/src/features/warehouse/components/overview/hourly/OperationalHourlyPriority.tsx:456` | Atraso de lo que debe salir hoy | Si `mustShipNotStarted > 0`, el borde es rojo. | El conteo ya viene en el board. | Corte actual y la regla de prioridad del backend. | El conteo está. El estado visual no viaja como campo. | Bajo | API. Un flag, igual que los highlights de la grilla. | Existen | Cliente con 1 sin empezar: marcado. Con 0: no. | S |

### Rates

Ruta: `/platform/rates`. Las tarifas de EasyPost llegan calculadas del backend. En el cliente solo está el avance del job.

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAT-01 | Avance de la corrida | `web/src/features/rates/model/format.ts:22` | % de avance | `min(100, round(hechos / total * 100))`. Si el total es 0, 0. | Progreso del job en el stream de rates. | La corrida activa. | El job ya trae hechos y total. El porcentaje no. | Bajo | API. | Existen | 1 de 4 = 25. Total 0 = 0. | S |

### Otros

| ID | Pantalla | Archivo:línea | Indicador | Fórmula | Entrada | Depende de | Backend | Riesgo | Destino | Datos | Prueba | Esfuerzo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OTH-01 | `/platform/settings/etl-status`, columna de duración | `web/src/features/etl-status/model/format.ts:22` | Duración de la corrida | `fin - inicio`. Menos de 60 minutos se muestra en minutos; si no, en horas. Negativo o vacío: "—". | `GET /etl/runs`. | Ninguno. | Las dos marcas de tiempo están. La duración no. | Bajo | `ops`. Es operación de plataforma, no del módulo `automations`. La parte de "minutos u horas" puede seguir siendo formato. | Existen | Inicio y fin a 90 minutos: 1.5 h, no un texto armado en el cliente. | S |

## 3. Duplicados y diferencias

La columna «Oficial» sigue la sección 6. Si dice «pendiente», la recomendación no sustituye al código hasta la confirmación del área.

| Indicador | Dónde | Fórmulas | Oficial |
|---|---|---|---|
| Estado del cumplimiento de presupuesto | FIN-03 tarjeta TOTAL; FIN-04 tabla y heatmap; tarjetas por línea | Tarjeta TOTAL: 100 / 80. Tabla y heatmap: 90 / 98. Tarjetas por línea: verde solo el mayor, rojo solo el menor (`card_ranking_colors`). El porcentaje de fondo sí es el mismo (`budget_compliance_pct`). | Pendiente de Finanzas. Recomendación: una sola regla, 100 / 90 (verde desde 100, amarillo desde 90, rojo por debajo). El ranking mejor/peor queda como dato aparte, no como color. |
| Estado del crecimiento | FIN-05 tabla; FIN-06 tarjeta; FIN-07 heatmap | Tabla: cualquier positivo es verde y el cero es neutro. Tarjeta: el cero es amarillo. Heatmap: verde solo desde 10 %. | Decidido: verde si es mayor que 0, rojo si es menor, neutro si es 0, en tarjeta, tabla y heatmap. La banda de 10 % no se usa salvo que se pida aparte. |
| % Compliance de deals | COM-01 detalle contra el resumen del API | Resumen: deals del equipo / 80. Detalle: promedio de (deals del comercial / 20). | Decidido y migrado en Commercial. «Team Compliance» es el equipo contra 80. «Avg. Rep Compliance» es el promedio de los comerciales contra 20. |
| Monto total del pipeline | COM-05 contra `commercial_kpi_matrix` | API: abierto + ganado + perdido. Respaldo del gráfico: abierto + ganado. | Pendiente de Comercial. Recomendación: el del backend, abierto + ganado + perdido. |
| In Full % mensual | KPI-03 contra `kpi_in_full_analysis._monthly_series` | Hoy los dos hacen `max(despachados - aprobados, 0) / despachados`. El gráfico puede cambiar el denominador por la serie de despachos de otra tarjeta. Con esa resta, un pendiente o un denegado sigue dentro del In Full. | Pendiente de Operaciones. Recomendación: el denominador es el total del propio análisis. Un pedido pendiente o denegado no cuenta como In Full hasta que se resuelve. Eso cambia la resta actual, que solo quita los aprobados. |
| Faltante y sobrante | KPI-04 contra `classify_issue_family` | El servidor trata como sobrante todo texto que empieza por "OVER ". El cliente solo el texto exacto "OVER", además de OVERAGE, EXCESS y SOBRANTE. | Decidido y migrado en Customer KPIs. «OVER PICK» es sobrante. |
| % Won de gestión | COM-03 contra `conversionPct` del mismo owner | Gráfico: cada mes, cerrados / creados. API: un solo % con la suma del año. | Decidido y migrado en Commercial. El del mes va en la serie. El anual queda en `annualWonPct`, con otro nombre. |
| Ocupación de bodega | WH-01 contra el % por pasillo | Tarjeta: racks ocupados / ubicaciones del catálogo. Pasillo: ocupadas / racks de ese pasillo. | Decidido: solo racks. Piso, muelle y el resto del catálogo no entran en el denominador. |
| Tendencia lineal | FIN-02 y el YTD de finanzas, contra TRA-04 | Finanzas: todos los meses, incluido el abierto. Transporte: el mes parcial no entra en la pendiente. | Decidido: el mes en curso queda fuera, como hoy en Transporte. La recta de Finanzas usa la misma regla. |
| Total y MoM de clientes por cantidad de líneas | FIN-01 contra `build_customer_bl_count_heatmap` | Coinciden, incluido el caso de mes anterior en cero. | Puede quedar la del backend. El cliente solo repite el cálculo si falta la fila. |
| % Won de deals creados y % de deals del pipeline | COM-02 y COM-04 | Coinciden con el API, a un decimal. El cliente ya no los recalcula. | La del API, migrada en Commercial. |
| Variación de transporte | TRA-01 contra `_ratio` | Coinciden: dividen por el valor absoluto del anterior. | La del backend, aplicada también al total de líneas. |
| Delta del tablero horario | WH-07 contra el correo | Coinciden: suma, o vacío si falta algún delta. | Una sola función en el read model, usada por pantalla y correo. |
| In Full cuando los filtros de sección están en Todos y el denominador no se sustituye | KPI-03 | La resta coincide con el API. | La del API, sin un segundo pase en el navegador. |

## 4. Read models y vistas

Solo nombres y responsabilidad. Sin código.

### Finance — `qct/modules/finance/`

| Read model | Responsabilidad |
|---|---|
| `budget_compliance_status` | Porcentaje y un solo estado para tarjeta, tabla y heatmap. La recomendación, pendiente de Finanzas, es verde desde 100, amarillo desde 90 y rojo por debajo. El ranking mejor/peor viaja como dato aparte, no como ese color (FIN-03, FIN-04). |
| `growth_status` | Estado único: verde si es mayor que 0, rojo si es menor, neutro si es 0. Sin banda de 10 % (FIN-05, FIN-06, FIN-07). |
| `customer_bl_heatmap` | Matriz ya hecha, con fila Total y MoM. El cliente no suma (FIN-01). |
| `alert_counts` | Los tres conteos y su suma (FIN-08). |
| `general_tariff_month` | Costo del mes por concepto, sumando las semanas del filtro (FIN-09). |
| `warehouse_billing_series` | Variación con su estado y los seis meses sin ceros inventados (FIN-10, FIN-11). |

| Vista o mart en `analytics` | Responsabilidad |
|---|---|
| `finance_monthly_bl` | Facturado, presupuesto, cumplimiento y crecimiento por línea y mes. |
| `finance_customer_month` | Clientes distintos, líneas y MoM. Alimenta el heatmap. |
| `finance_quotes_won_month` | Conteo e importe WON por mes. La recta excluye el mes en curso (FIN-02), igual que la de transporte. |
| `finance_tariff_week` | Cantidad, pedidos y costo semanal por cliente y concepto. La suma del mes no vive aquí. |

Endpoints que pasarían a devolver la cifra lista: `GET /finance/summary`, `GET /finance/charts`, `GET /finance/tables`, `GET /finance/stream`, `GET /finance/general-tariff`, `GET /finance/warehouse-billing`.

### Commercial — `qct/modules/commercial/`

| Read model | Responsabilidad |
|---|---|
| `deals_created` | Creados, ganados y dos cumplimientos con nombre propio: «Team Compliance» (equipo contra 80) y «Avg. Rep Compliance» (promedio de comerciales contra 20). El mes de lo abierto es la creación; el de lo ganado es el cierre (COM-01, COM-02, COM-07). |
| `monthly_management` | % Won de cada mes en la serie. El % del año va en otra columna, con otro nombre (COM-03). |
| `pipeline_by_owner` | Total recomendado: abierto + ganado + perdido, pendiente de que Comercial lo confirme. % de monto, % de deals y rankings (COM-04, COM-05). |
| `priority_work` | Probabilidad normalizada a 0–100 en el backend, y el estado sobre esa escala (COM-06). |

| Vista o mart | Responsabilidad |
|---|---|
| `commercial_deal_month` | Deals por mes, comercial y línea. Abiertos por fecha de creación; ganados por fecha de cierre. Desde `bigin_deal_analytics`. |
| `commercial_pipeline_snapshot` | Abierto, ganado y perdido por comercial, para el filtro vigente o el último corte. |

Endpoints: `GET /commercial/charts`, `GET /commercial/tables`, `GET /commercial/stream`.

### Customer KPIs — `qct/modules/warehouse/`

Inbound, outbound e in-full son operación de almacén. El read model vive en `warehouse`, no en un módulo nuevo. La pantalla sigue en `web/src/features/customer-kpi/`.

| Read model | Responsabilidad |
|---|---|
| `kpi_summary_status` | On-time, in-full y atraso. Hoy las bandas son 95 y 99 en el dominio, porque Settings no guarda umbrales. `quantityReceivedPctAccent` sigue sin conectar (KPI-01, KPI-02). |
| `in_full_analysis` | Faltante y sobrante con la familia del servidor, incluido «OVER PICK» como sobrante. La participación sale de la API. Pendiente de Operaciones: el denominador mensual y la resta de pendientes y denegados (KPI-03, KPI-04, KPI-05). |

| Vista o mart | Responsabilidad |
|---|---|
| `warehouse_inout_month` | Pedidos, a tiempo, tarde, cantidad esperada y recibida, por cliente y mes. |
| `warehouse_in_full_month` | Novedades por pedido, familia, estado y responsable, más el In Full del mes sin filtro de sección. |

Endpoints: `GET /kpi/inbound/summary`, `GET /kpi/outbound/summary`, `GET /kpi/outbound/in-full/analysis`, y los streams de inbound y outbound.

### Transportation — `qct/modules/transport/`

| Read model | Responsabilidad |
|---|---|
| `service_summary` | Totales, participación, GP y variación (TRA-01, TRA-02, TRA-03, TRA-08). El 15 % de GP es configuración, no una constante. Las bandas de participación tampoco quedan fijas en el código; el número lo confirman Finanzas o Transporte. |
| `service_trend` | Recta solo con meses cerrados, y suma de líneas según el modo (TRA-04, TRA-05). |

| Vista o mart | Responsabilidad |
|---|---|
| `transport_service_month` | Ingreso, servicios y GP por línea y mes, desde `bi_smart_services_report_all`. |

Endpoints: `GET /brokerage/summary-panel`, `GET /brokerage/charts`, `GET /brokerage/stream`.

### Quotes — `qct/modules/quotes/`

`target-architecture.md` asigna `freight_quote_*` a `quotes`, no a `transport`.

| Read model | Responsabilidad |
|---|---|
| `freight_quote_month` | Participación y embudo de cuatro estados: creadas, respondidas, abiertas y canceladas. Cancelada no entra en abiertas ni en respondidas (TRA-06, TRA-07). |

| Vista o mart | Responsabilidad |
|---|---|
| `quotes_freight_month` | Cotizaciones por estado, servicio y preparador. |

Endpoint: `GET /brokerage/freight-quotes`, hasta que el HTTP de cotizaciones viva en el módulo `quotes`.

### Warehouse — `qct/modules/warehouse/`

| Read model | Responsabilidad |
|---|---|
| `storage_snapshot` | Ocupación y libres solo sobre racks, multi-SKU por SKU, ranking de clientes y cliente dominante (WH-01 a WH-05). |
| `hourly_board` | Hora pico, totales del tablero y flag de "debe salir y no ha empezado" (WH-06, WH-07, WH-08). Lo usa también el correo. |

| Vista o mart | Responsabilidad |
|---|---|
| `warehouse_storage_day` | Un snapshot por `etl_date`. Ocupación y libres solo sobre racks. Multi-SKU cuenta por SKU aunque el cliente sea uno. Ranking de clientes. |
| `warehouse_hourly_snapshot` | Corte horario ya agregado. No sustituye el read model del día en curso. |

Endpoints: `GET /warehouse/locations/occupancy`, `GET /operational-overview/hourly`.

### Rates y ETL

| Read model | Responsabilidad |
|---|---|
| `qct/modules/rates/` `quote_run_progress` | Hechos, total y porcentaje (RAT-01). |
| `ops` `etl_run` | Duración en segundos (OTH-01). Es operación de plataforma, no `automations`. El formato minutos/horas se queda en la UI. |

No hace falta un mart de tarifas para RAT-01. Las tarifas cotizadas siguen saliendo del flujo actual de EasyPost.

## 5. Orden recomendado

Se mantiene Finance → Commercial → Customer KPIs → Transportation → Rates. Warehouse cierra lo que el inventario dejó suelto, no se adelanta: su riesgo es operativo y no compite con presupuesto ni con margen. Dentro de cada módulo, primero lo que hoy puede mostrar dos cifras distintas.

### Finance

FIN-01, FIN-02, FIN-05, FIN-06, FIN-07, FIN-08, FIN-09, FIN-10 y FIN-11 quedaron migrados en el paso 2. Sigue pendiente:

1. FIN-03 y FIN-04. Una sola banda de cumplimiento en cuanto Finanzas confirme 100/90. El ranking mejor/peor no pinta la tarjeta.

El tarifario no tiene columna de moneda. FIN-09 suma los costos semanales. La decisión 16 sigue abierta para el resto de los importes.

### Commercial

Paso 2, 2026-11-27. COM-01, COM-02, COM-03, COM-04, COM-06 y COM-07 quedaron migrados. Sigue pendiente:

1. COM-05. El total del gráfico sigue con el respaldo abierto + ganado hasta que Comercial confirme abierto + ganado + perdido.

`bigin_deal_analytics` sigue siendo la fuente. No hay pipeline nuevo.

### Customer KPIs

Paso 2, 2026-11-27. KPI-01, KPI-02, KPI-04 y KPI-05 quedaron migrados. Sigue pendiente:

1. KPI-03. El gráfico mensual conserva su denominador hasta que Operaciones confirme el total del análisis.
2. `quantityReceivedPctAccent`. Sigue sin usar. No se conecta ni se borra.

Settings no guarda bandas. El estado usa 95 y 99. La tabla `kpi_customer_band` queda propuesta y no creada. Los pedidos y `kpi_in_full_novedad` siguen siendo la fuente.

### Transportation

Paso 2, 2026-11-27. TRA-01, TRA-04, TRA-05, TRA-06, TRA-07 y TRA-08 quedaron migrados. Sigue pendiente:

1. TRA-02 y TRA-03. Las bandas de participación y el GP desde 15 % esperan el número de Finanzas o Transporte. El marcador `PENDING_THRESHOLDS` no pinta la pantalla.

`bi_smart_services_report_all` no tiene columna de moneda. La suma sigue como hoy. El marco de Primus conserva la clave `brokerage`. El contrato nuevo se versiona con `TRANSPORT_PAYLOAD_VERSION` (`trend-funnel-1`) para un caché de respuesta que todavía no existe.

### Rates

RAT-01 al final. No hay una cifra de tarifa calculada en el navegador.

### Warehouse, para cerrar

1. WH-01 y WH-02. El denominador es solo racks.
2. WH-07, para que pantalla y correo no se copien la suma.
3. WH-03, WH-04 y WH-05, en el mismo snapshot. Multi-SKU cuenta por SKU aunque haya un solo cliente.
4. WH-06 y WH-08.

Receiving no entra en esta cola: el ejemplo de ASN abierto ya está en `qct/modules/warehouse/`.

### Otros

OTH-01, en `ops`, cuando se toque la pantalla de ETL. No bloquea a Finanzas.

## 6. Decisiones

Registradas el 2026-11-27 a partir de las recomendaciones de negocio. «Decidida» se implementa así. «Pendiente» no se implementa hasta la confirmación.

| # | Tema | Estado | Regla |
|---|---|---|---|
| 1 | Estado del cumplimiento de presupuesto | Pendiente de Finanzas | Una sola regla en tarjeta, tabla y heatmap. Recomendación: verde desde 100, amarillo desde 90, rojo por debajo. El ranking mejor/peor queda como dato aparte, no como color. |
| 2 | Color del crecimiento | Decidida y migrada en Finanzas y Transporte | Verde si es mayor que 0, rojo si es menor, neutro si es 0. La banda de 10 % no se usa. El estado viaja como `positive`, `negative` o `neutral`. |
| 3 | Total del pipeline | Pendiente de Comercial | Usar abierto + ganado + perdido, que es el total del backend. El gráfico deja de sumar solo abierto + ganado. |
| 4 | % Compliance en modo detalle | Decidida y migrada en Commercial | Dos indicadores: «Team Compliance» (el equipo contra 80) y «Avg. Rep Compliance» (el promedio de los comerciales contra 20). |
| 5 | % Won en gestión mensual | Decidida y migrada en Commercial | La serie mensual muestra el % del mes. El anual va en otra columna, con su propio nombre. |
| 6 | Fecha que define el mes de un deal | Decidida y se mantiene en Commercial | Se mantiene la regla actual: creación para los abiertos y cierre para los ganados. |
| 7 | Denominador y composición del In Full | Pendiente de Operaciones | El denominador es el total del propio análisis, no la serie de despachos. Un pedido pendiente o denegado no cuenta como In Full hasta que se resuelve. Hoy el código solo resta los aprobados, así que esta frase cambia el numerador. |
| 8 | «OVER PICK» | Decidida y migrada en Customer KPIs | Es sobrante, como ya hace el servidor. La pantalla usa esa clasificación. |
| 9 | Bandas 95/99 de on-time e in-full | Decidida y migrada en Customer KPIs | Salen de Customer KPI Settings por cliente. Si el cliente no tiene valor, el defecto es 95 y 99. Hoy Settings no tiene el campo, así que el defecto vive en el dominio. |
| 10 | `quantityReceivedPctAccent` (95/90) | Decidida como cierre, con dos salidas válidas | Se usa en la tarjeta de cantidad recibida, o se borra. No queda código sin uso. |
| 11 | Mes en curso en la recta de tendencia | Decidida y migrada en Finanzas y Transporte | El mes calendario en curso queda fuera de la pendiente. El punto se dibuja. Un mes cerrado permanece en la recta. |
| 12 | Umbrales de GP % y participación | Pendiente de Finanzas o Transporte | El 15 % de GP es el valor inicial, guardado como configuración, no como constante del frontend. Las bandas de participación (hoy 10 % y 25 %) siguen el mismo criterio; falta el número. |
| 13 | Denominador de la ocupación | Decidida | Solo racks. Piso, muelle y otras ubicaciones no entran, porque no se ocupan igual. |
| 14 | Multi-SKU con un solo cliente | Decidida | Cuenta igual. Lo que se mide es el SKU, no cuántos clientes hay en la ubicación. |
| 15 | Canceladas en el embudo | Decidida y migrada en Transporte | Cuarto estado. No entran en abiertas ni en respondidas. |
| 16 | Moneda | Pendiente de confirmar | Hay que confirmar que finanzas, pipeline y transporte están en USD. Si no, el read model conserva la moneda y no suma importes de monedas distintas. |
| 17 | Escala de la probabilidad | Decidida y migrada en Commercial | Siempre 0–100, normalizada en el backend. Las bandas 50 / 75 / 90 se leen sobre esa escala. |

Quedan seis confirmaciones antes de codificar lo que depende de ellas: Finanzas (1 y, junto con Transporte, 12), Comercial (3), Operaciones (7), la moneda (16) y si la tarjeta de cantidad recibida se pinta o la función se borra (10). El resto de esta sección ya puede guiar el read model.
