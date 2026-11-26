# 02. Navegación

Referencias: `design-proposals/ct-cabina-2026-11/A_Grafito_original_1_Centro_de_control.png` (barra) y `A_Grafito_Menu_opcion_1_Panel_blanco_Transporte.png` (menú de módulo aprobado).

## 1. Barra superior flotante

Es la misma en la plataforma y en la página pública. Flota sobre el contenido, separada de los bordes.

| Propiedad | Valor |
|---|---|
| Posición | Fija, `top: 14px` (plataforma) o `16px` (pública), `left/right: 20px` |
| Alto | 52 px en la plataforma, 60 px en la pública |
| Relleno | `0 8px 0 18px` |
| Fondo | `#0E1013` (pública: `rgba(14,16,19,.92)` con `backdrop-filter: blur(10px)`) |
| Radio | 16 px |
| Sombra | `--sh-bar` |
| Capa | `z-index: 50` |

**Anatomía, de izquierda a derecha:**
1. Logo Quick.us claro, 22 px de alto.
2. Separador vertical de 1 × 22 px, color `--bar-sep`.
3. Módulos: Home, Transportation, Warehouse, Customer KPIs, Commercial, Finance, AI Agents.
4. A la derecha: buscador ("Search or run" con atajo `Ctrl K`, 36 px de alto, 200–212 px de ancho), campana con punto amarillo de aviso, ajustes y avatar amarillo con iniciales.

En la página pública, la derecha muestra el selector EN/ES y el botón Sign In en lugar del buscador y el avatar.

**Botón de módulo:**

| Estado | Estilo |
|---|---|
| Normal | Alto 36 px, relleno `0 10–11px`, radio 10 px, texto 13 px peso 500, color `--bar-tx`, flecha `chevron-down` de 12 px al 55% de opacidad |
| Hover | Fondo `--bar-open`, texto blanco |
| Activo (módulo actual) | Fondo amarillo, texto `#0B0C0E` peso 600, ícono del módulo de 15 px a la izquierda |
| Menú abierto | Fondo `--bar-open`, texto blanco, flecha girada 180° y opacidad 1 |
| Con contador | Pastilla mono de 10.5 px, peso 600, radio 5 px, fondo amarillo y texto oscuro (ej.: AI Agents 4) |

Home y AI Agents no llevan flecha porque no abren menú.

## 2. Menú de módulo: panel blanco (aprobado)

Se abre al hacer clic en un módulo con flecha. Es un panel blanco sólido sobre la barra negra, nunca un panel negro.

| Propiedad | Valor |
|---|---|
| Posición | `top: 76–88px`, alineado bajo el módulo, con una flecha (caret) de 12–14 px apuntando al botón |
| Ancho | 1040–1060 px (máximo `calc(100% - 32px)`) |
| Fondo | `#FFFFFF`, borde `1px solid #E1E4E8`, radio 16 px, sombra `--sh-menu` |
| Fondo de página | Capa `rgba(14,16,19,.22)` con `backdrop-filter: blur(2px)` |
| Animación | Opacidad y escala desde 0.985 en 180–220 ms |

**Anatomía:**

1. **Encabezado** (relleno `14px 20px`, borde inferior `#E8EAED`): caja amarilla de 36 px con el ícono del módulo, nombre (15 px, 600), descripción (12.5 px, `--t3`) y a la derecha "Open dashboard ›" (13 px, 500).
2. **Columnas** (grid `1.1fr 1fr 1fr`, divisores verticales `#E8EAED`):
   - Encabezados de grupo: **Operate**, **Analyze**, **Configure** (12 px, 600, `--t3`).
   - Cada opción: relleno `9px 10px`, radio 10 px, caja de ícono de 34 × 34 px (radio 9, fondo `#F3F4F6`, borde `#E5E7EB`), título 13.5 px 600 con contador mono opcional, descripción 12 px `--t3`.
   - Opción activa o en hover: fondo `#F5F6F7`, caja de ícono amarilla y flecha `›` a la derecha.
3. **Lateral** (280–300 px, fondo `#F8F9FA`, borde izquierdo):
   - Tarjeta del agente del módulo: fondo `#FFF8D6`, borde `#F3DF77`, radio 12. Lleva nombre, estado "Active" en `#6E5600`, una línea de resumen, barra de avance amarilla de 4 px y botón principal de ancho completo.
   - "Recently viewed": filas de 38 px con identificador, contexto y tiempo.
4. **Pie** (alto 42 px, borde superior): atajo "`G` + letra opens <module> from any page" y "Pin to menu" con ícono.

**Comportamiento:**
- Se cierra con Esc, con clic fuera del panel o al elegir una opción.
- Atajo `G` seguido de la inicial del módulo abre su menú.
- Solo hay un menú abierto a la vez.
- Al elegir una opción, el panel se cierra y la página navega.
- En celular (≤ 860 px), el panel ocupa el ancho, las columnas se apilan y el panel se desplaza por dentro.

## 3. Sub-navegación del módulo

Va debajo de la barra, dentro de la página. Muestra en qué parte del módulo estás.

| Elemento | Estilo |
|---|---|
| Identificador del módulo | Caja amarilla de 30 × 30 px (radio 8) con el ícono, más el nombre (14 px, 600) |
| Separador | Línea vertical de 1 × 22 px, `--b2` |
| Pastillas | Contenedor blanco con borde `--b1`, radio 11, relleno 3 px, sombra `--sh`. Cada pastilla mide 30 px de alto, relleno `0 12px`, radio 8, 13 px |
| Pastilla activa | Fondo `#0E1013`, texto blanco peso 600 |
| Contador en pastilla | Mono 11 px, radio 5, fondo `--s3` (en la activa, blanco al 14%) |
| Frescura de datos | A la derecha: punto verde "en vivo" y "Data as of 10:00 AM" (12.5 px, `--t2`) |

Ejemplos aprobados:
- Warehouse: 3D Map, Status Out, Status In, Replenishment, Picking by Hour.
- Customer KPIs: Inbound, Outbound, Volume Trends, Value Stream.
- Finance: Dashboard, Budget Compliance, YTD by Line, Billing.
- Commercial: Deal Funnel, Pipeline by Commercial, Won vs Invoiced, Priority Work.

## 4. Migas

Solo en páginas fuera de un módulo (ajustes, perfil): texto de 12.5 px `--t3`, separador `/` al 50% de opacidad y el último elemento en `--t1` peso 500. Dentro de un módulo, la sub-navegación reemplaza las migas.

## 5. Indicador lateral (página pública)

- Fijo a la derecha, centrado en vertical.
- Una marca por sección: raya de 14 × 2 px en `--inkline2`; la activa mide 26 px y es amarilla.
- El nombre aparece solo al pasar el mouse.
- Se oculta a 1240 px o menos.

## 6. Navegación en celular

- A 860 px o menos, la barra muestra solo el logo, EN/ES, Sign In (o el avatar) y un botón de hamburguesa de 40 × 40 px.
- El menú desplegado es una tarjeta oscura (`--ink`, borde `--inkline`, radio 16, relleno 10 px) con enlaces de 46 px de alto.
- Los enlaces cierran el menú al tocarse.

## 7. Botón flotante de cotización (página pública)

| Propiedad | Valor |
|---|---|
| Posición | Fija, `right: 24px; bottom: 24px` (16 px en celular) |
| Forma | Pastilla de 56 px de alto (50 px en celular), fondo amarillo, texto `#0B0C0E` 15 px 700 |
| Ícono | Círculo `#0E1013` de 40 px con camión amarillo y un pulso suave de 2.4 s |
| Mensaje | Burbuja blanca de 260 px (210 px en celular) "Need to Move Freight?". Aparece una vez por sesión a los 5 s, se cierra sola a los 7 s y tiene botón de cerrar |

La cotización pública solo se abre desde "Get a Quote" en la barra o desde este botón.
