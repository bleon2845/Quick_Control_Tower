# 01. Fundamentos

## 1. Color

### 1.1 Cabina clara (plataforma interna)

| Token | Valor | Uso |
|---|---|---|
| `--bg` | `#E9EBEE` | Fondo de página |
| `--s1` | `#FFFFFF` | Tarjetas, tablas, paneles, campos |
| `--s2` | `#F6F7F8` | Filas al pasar el mouse, fila de totales, cajas internas |
| `--s3` | `#EEF0F2` | Fondo de controles segmentados, pistas de barras, avatares |
| `--b1` | `#DDE0E5` | Bordes de tarjetas y divisores |
| `--b2` | `#CDD1D7` | Bordes de campos y botones secundarios |
| `--t1` | `#0E1013` | Texto principal y títulos |
| `--t2` | `#4F5560` | Texto secundario, etiquetas |
| `--t3` | `#848A94` | Texto terciario, ayudas, ejes de gráficas |
| `--y` | `#FDD402` | Amarillo Quick: acción principal, elemento activo, serie principal |
| `--y-ink` | `#6E5600` | Texto sobre fondo amarillo suave |
| `--y-soft` | `rgba(253,212,2,.24)` | Fondo amarillo suave (insignias, notas del agente) |
| `--pos` | `#13834A` | Positivo, a tiempo, completado |
| `--neg` | `#D23B3B` | Negativo, vencido, urgente, error |
| `--warn` | `#B86200` | Advertencia, pendiente, diferencia |
| `--info` | `#45526B` | Informativo, neutro con énfasis |
| `--ink-chart` | `#3A3F47` | Serie de comparación en gráficas, barras secundarias |
| `--slate` | `#5F6B85` | Líneas de tendencia secundarias (sparklines) |

**Encabezado de tabla (tinta, título claro y línea amarilla).** Lámina: [02-tablas-fijas.jpg](img/02-tablas-fijas.jpg).

| Token | Valor | Uso |
|---|---|---|
| `--th-bg` | `#1F232A` | Fondo del encabezado de toda tabla |
| `--th-tx` | `#E6E8EB` | Título de cada columna y texto claro sobre tinta |
| `--th-icon` | `#8D9199` | Ícono de orden inactivo |
| `--th-accent` | `#FDD402` | Solo la línea inferior de 2 px y la flecha de la columna ordenada |

El título de columna es `#E6E8EB` (`--th-tx`) sobre `#1F232A`, en una sola fila. El amarillo `#FDD402` no se usa como color de ese título: es únicamente la línea bajo el encabezado.

### 1.2 Barra superior (igual en las dos variantes)

| Token | Valor | Uso |
|---|---|---|
| `--bar-bg` | `#0E1013` | Fondo de la barra |
| `--bar-tx` | `#B3B7BE` | Texto de los módulos no activos |
| `--bar-act` | `#FDD402` | Fondo del módulo activo |
| `--bar-act-tx` | `#0B0C0E` | Texto del módulo activo |
| `--bar-open` | `rgba(255,255,255,.09)` | Fondo del módulo cuyo menú está abierto |
| `--bar-search` | `rgba(255,255,255,.07)` | Fondo del buscador |
| `--bar-search-tx` | `#8D9199` | Texto del buscador |
| `--bar-sep` | `rgba(255,255,255,.12)` | Separador vertical |
| `--bar-sh` | `0 18px 44px -18px rgba(0,0,0,.7)` | Sombra de la barra |

### 1.3 Grafito oscuro (página pública, acceso y cotización)

| Token | Valor | Uso |
|---|---|---|
| `--ink` | `#0E1013` | Fondo de página |
| `--ink2` | `#15181D` | Tarjetas y elementos activos |
| `--ink3` | `#1F232A` | Íconos en caja, pistas de barras, botón activo |
| `--inkline` | `#2A2E35` | Bordes |
| `--inkline2` | `#3A3F47` | Bordes de campos y botones secundarios |
| `--d1` | `#EDEEF0` | Texto principal |
| `--d2` | `#A6AAB2` | Texto secundario |
| `--d3` | `#6E737C` | Texto terciario |
| `--pos-d` | `#22C55E` | Indicador "en vivo" y positivo sobre oscuro |

Fondo de página oscuro: retícula de puntos `radial-gradient(rgba(255,255,255,.05) 1px, transparent 1px)` con tamaño `28px 28px`.

### 1.4 Reglas de color

- El amarillo nunca lleva texto blanco. Sobre amarillo, el texto es `#0B0C0E`.
- Un solo elemento amarillo fuerte por zona de atención: el botón principal o el módulo activo, no los dos en la misma fila.
- Verde, rojo y ámbar solo comunican estado. No se usan como decoración.
- Las gráficas usan amarillo para la serie principal o el periodo actual, y `#3A3F47` para la comparación (ver [03-componentes.md](03-componentes.md#9-gráficas)).
- Contraste mínimo 4.5:1 para texto normal. `--t3` sobre `--s1` solo para texto de 12 px o más que no sea esencial.

### 1.5 Colores heredados

Estos valores ya estaban en las gráficas, el acceso y la cotización. No son `--t1`, `--t3` ni `--neg`: esos tokens de Cabina tienen otro hex. El nombre nuevo conserva el valor.

| Token | Valor | Uso |
|---|---|---|
| `--chart-ink` | `#1C1B19` | Tinta de serie, título de sección y botón primario sobre Cabina |
| `--chart-muted` | `#8D887D` | Serie secundaria y texto terciario de gráfica |
| `--chart-gold` | `#B8860B` | Oro de compliance y de la serie FTL |
| `--chart-silver` | `#A5A5A5` | Barra plata |
| `--error-ink` | `#A8332B` | Texto de error ya aprobado |
| `--error-wash` | `#F6E3DF` | Fondo de ese error |
| `--on-ink` | `#F4F1E8` | Texto crema sobre tinta |
| `--warm-paper` | `#F4F1EA` | Papel del acceso y trama clara |
| `--quote-ink` | `#1C1B19` o `#EDEEF0` | Texto del formulario. La piel pública lo pasa a Grafito; la de plataforma, a Cabina |

El resto de las series (mapa, facturación, estados) está en `web/src/styles/cabina-tokens.css` con el mismo hex de antes. Una opción de ECharts puede repetir ese hex porque el canvas no acepta `var()`. Un hex que no esté en ese archivo hace fallar `check:design`.

## 2. Tipografía

**Familias:** IBM Plex Sans (400, 500, 600 y 700) para todo el texto. IBM Plex Mono (400 y 500) solo para identificadores: números de cotización, SKU, ubicaciones, atajos de teclado y código. En Next.js se cargan con `next/font/google`.

Ajustes globales: `-webkit-font-smoothing: antialiased`, `font-feature-settings: "tnum", "cv11"`. Las cifras usan `font-variant-numeric: tabular-nums`.

### 2.1 Escala de la plataforma (Cabina clara)

| Estilo | Tamaño / interlineado | Peso | Espaciado | Uso |
|---|---|---|---|---|
| `page-title` | 22 / 1.2 | 600 | −0.02em | Título de página (`h1`) |
| `page-subtitle` | 13 / 1.45 | 400, `--t2` | 0 | Línea bajo el título |
| `kpi-value` | 28 / 1 | 600 | −0.03em | Cifra de tarjeta KPI |
| `section-title` | 17 / 1.2 | 600 | −0.015em | Título de sección del módulo (`h2`), con marca amarilla de 4 × 18 px (ver [04-plantillas-de-pagina.md](04-plantillas-de-pagina.md#11-secciones-del-módulo-titled-sections-aprobado)) |
| `card-title` | 13.5 / 1.3 | 600 | −0.005em | Título de tarjeta (`h3`) |
| `body` | 13 / 1.45 | 400 | 0 | Texto base, celdas de tabla |
| `label` | 12.5 / 1.4 | 500, `--t2` | 0 | Etiquetas, tabs, segmentos |
| `caption` | 11.5 / 1.4 | 400, `--t3` | 0 | Ayudas, notas bajo KPI, ejes |
| `table-head` | 12 / 1 | 600, `#FDD402` sobre `--th-bg` | 0 | Encabezado de tabla |
| `mono` | 12 / 1.4 | 400–500 | −0.01em | Identificadores |

### 2.2 Escala de la página pública (Grafito oscuro)

| Estilo | Tamaño | Peso | Uso |
|---|---|---|---|
| `hero-title` | `clamp(34px, 4.6vw, 60px)` / 1.06 | 600, −0.025em | Titular de portada |
| `section-title` | `clamp(26px, 2.6vw, 36px)` / 1.15 | 600, −0.02em | Título de sección (`h2`) |
| `section-lead` | 16.5 / 1.55 | 400, `--d2` | Texto bajo el título |
| `dot-title` | Alto del contenedor 84–124 px | 600 | Título formado por la animación de puntos |
| `card-title-lg` | 16–17 | 600 | Tarjetas de beneficios, servicios, agentes |
| `body-lg` | 15 / 1.55 | 400 | Texto base |

### 2.3 Reglas tipográficas

- Títulos en Title Case (ver [05-contenido-y-accesibilidad.md](05-contenido-y-accesibilidad.md#1-títulos)).
- Subtítulos y textos de apoyo en sentence case.
- Nada en mayúsculas sostenidas, salvo siglas (KPI, FTL, ASN, YTD).
- Líneas de texto corrido de 80 caracteres como máximo.

## 3. Espaciado

Base de 2 px con una escala corta. Las separaciones entre elementos usan `gap`.

| Token | Valor | Uso típico |
|---|---|---|
| `space-1` | 2 px | Entre pastillas de sub-navegación |
| `space-2` | 4 px | Ícono y texto muy juntos |
| `space-3` | 6 px | Ícono y texto en botones e insignias |
| `space-4` | 8 px | Elementos de una fila de controles |
| `space-5` | 12 px | Entre tarjetas del tablero, entre tarjetas KPI |
| `space-6` | 16 px | Relleno interno de tarjetas, entre bloques |
| `space-7` | 20 px | Margen lateral de la barra superior |
| `space-8` | 24 px | Margen lateral de página en la plataforma |
| `space-9` | 32 px | Margen lateral de página pública |

Página de plataforma: relleno `80px 24px 20px` (los 80 px de arriba dejan lugar a la barra flotante).

## 4. Radios

| Token | Valor | Uso |
|---|---|---|
| `radius-xs` | 3–4 px | Barras de gráficas, casillas |
| `radius-sm` | 6 px | Insignias, segmentos internos |
| `radius-md` | 8 px | Botones, campos, pastillas de sub-navegación |
| `radius-lg` | 10 px | Botones grandes, ítems del menú, avisos internos |
| `radius-xl` | 12 px | Tarjetas, tablas |
| `radius-2xl` | 16 px | Barra superior, panel de menú, tarjetas de la página pública |
| `radius-full` | 999 px | Avatares, puntos de estado, botón flotante |

## 5. Sombras

| Token | Valor | Uso |
|---|---|---|
| `--sh` | `0 1px 2px rgba(14,16,19,.06), 0 10px 26px -18px rgba(14,16,19,.3)` | Tarjetas de la plataforma |
| `--sh-bar` | `0 18px 44px -18px rgba(0,0,0,.7)` | Barra superior |
| `--sh-menu` | `0 40px 90px -30px rgba(14,16,19,.45)` | Panel de menú de módulo |
| `--sh-pop` | `0 24px 60px -20px rgba(0,0,0,.45), 0 2px 6px rgba(0,0,0,.12)` | Modales, ventanas sobre fondo oscuro |
| `--sh-primary` | `0 1px 0 rgba(255,255,255,.35) inset, 0 1px 2px rgba(0,0,0,.25)` | Botón principal |

## 6. Íconos

- Juego: `lucide-react`, trazo de 1.7 px (1.9 px en ítems activos), terminaciones redondeadas.
- Tamaños: 15 px en botones y barra, 16 px en tablas e insignias, 18–20 px en cajas de ícono, 22 px en opciones grandes.
- Caja de ícono: cuadrado de 28–36 px, radio 8–9 px, fondo `--s3` o `#F3F4F6`; en estado activo o destacado, fondo amarillo con ícono `#0B0C0E`.
- Íconos de módulos: Transportation `truck`, Warehouse `box`, Customer KPIs `gauge`, Finance `dollar-sign`, Commercial `users`, AI Agents `sparkles`, Home `home`.

## 7. Movimiento

| Caso | Duración | Curva |
|---|---|---|
| Hover de botones y filas | 120–150 ms | `ease` |
| Apertura del menú de módulo | 180–220 ms (opacidad y escala desde 0.985) | `cubic-bezier(.2,.8,.2,1)` |
| Cambio de vista o paso | 350–500 ms | `cubic-bezier(.2,.8,.2,1)` |
| Llenado de barras al aparecer | 1.1–1.2 s | `cubic-bezier(.2,.8,.2,1)` |
| Paginación por secciones (pública) | 900 ms | `easeInOutCubic` |

Con `prefers-reduced-motion: reduce`, todas las animaciones se reducen a 0.01 ms y la animación de puntos queda en su forma final.

## 8. Capas y puntos de quiebre

**Capas (z-index):** contenido 1 · indicador lateral 40 · botón flotante 44 · vista de cotización 45 · fondo del menú 48 · menú de módulo 49 · barra superior 50 · etiqueta de mockup 60 · acceso 100 · vista posterior al acceso 120.

**Puntos de quiebre:**

| Ancho | Tailwind | Cambio principal |
|---|---|---|
| ≤ 1240 px | `xl` | Se oculta el indicador lateral |
| ≤ 1100 px | `lg` | Dos columnas pasan a una; tarjetas de 4 pasan a 2 |
| ≤ 960 px | `md` | Las secciones dejan de medir una pantalla exacta |
| ≤ 860 px | `md` | La barra superior pasa a menú de hamburguesa |
| ≤ 560 px | `sm` | Todo a una columna; opciones de formulario en 2 columnas |

## 9. Uso en Tailwind

`web/tailwind.config.js` expone los tokens de [tokens.css](tokens.css):

```js
// web/tailwind.config.js (extracto)
theme: {
  extend: {
    colors: {
      cabina: {
        bg: "var(--bg)", s1: "var(--s1)", s2: "var(--s2)", s3: "var(--s3)",
        b1: "var(--b1)", b2: "var(--b2)", t1: "var(--t1)", t2: "var(--t2)", t3: "var(--t3)",
        pos: "var(--pos)", neg: "var(--neg)", warn: "var(--warn)", info: "var(--info)",
      },
      th: { bg: "var(--th-bg)", tx: "var(--th-tx)", icon: "var(--th-icon)", accent: "var(--th-accent)" },
      quick: { yellow: "#FDD402", ink: "#0E1013" },
      grafito: {
        ink: "var(--ink)", ink2: "var(--ink2)", ink3: "var(--ink3)",
        line: "var(--inkline)", line2: "var(--inkline2)",
        d1: "var(--d1)", d2: "var(--d2)", d3: "var(--d3)",
      },
    },
    fontFamily: { sans: ["var(--font-plex-sans)"], mono: ["var(--font-plex-mono)"] },
    borderRadius: { card: "12px", panel: "16px" },
    boxShadow: { card: "var(--sh)", bar: "var(--sh-bar)", menu: "var(--sh-menu)", pop: "var(--sh-pop)" },
  },
}
```
