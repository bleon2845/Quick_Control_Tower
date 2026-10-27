# Page UI — títulos, copy, tipografía y alertas

Estándar visual del chrome de página en la plataforma autenticada. Después del login no hay modo oscuro: `AppShell` envuelve el contenido en `data-theme="ledger"`. El sidebar sigue negro.

Al crear otra página, citar este documento y reutilizar `ModulePageHeader`, `KpiSectionTitle` y `ChartCard`. No inventar un segundo tema.

**Citar así:** *usar el estándar de [page-ui.md](page-ui.md).*

KPI cards: [cards-ui.md](cards-ui.md). Gráficos: [graphs-ui.md](graphs-ui.md). Tablas: [tables-ui.md](tables-ui.md).

La landing (`/`) y `/quotes` usan `.qct-public` (mismos tokens, sin los remaps de plataforma). Login: modal en la landing. Activación: [SetupPassword.md](../modules/SetupPassword.md).

---

## 1. Tokens Ledger

Definidos en `globals.css` bajo `[data-theme="ledger"]` y en Tailwind `ledger.*`.

| Token | Hex | Uso |
|-------|-----|-----|
| Paper | `#FAF8F4` | Fondo de la columna principal |
| Surface | `#FFFFFF` | Tarjetas, selects, paneles |
| Rule | `#D9D4C8` | Bordes |
| Rule soft | `#E8E4DA` | Separadores internos |
| Ink | `#1C1B19` | Títulos, valores, botón primario |
| Ink 2 | `#5C5850` | Labels, subtítulos |
| Ink 3 | `#8D887D` | Meta, “N orders” |
| Pos / pos-bg | `#1F6F4A` / `#E6F0E8` | Alto, éxito |
| Mid / mid-bg | `#8A6400` / `#FBF3D0` | Medio. La barra es `#FDD402`; el texto nunca es `#FDD402` sobre claro |
| Neg / neg-bg | `#A8332B` / `#F6E3DF` | Bajo, error |
| Neutral / neutral-bg | `#A9A498` / `#F0EDE6` | Sin señal |

**Fuentes**

| Rol | Familia | Clase |
|-----|---------|--------|
| Título de página y de sección | Serif | `font-serif` |
| Valores, cuerpo, tablas, botones | Inter | `font-sans` |
| Marca / landing | Outfit | `font-display` |

**Casing.** El kicker de página y el label de tarjeta van en MAYÚSCULAS. El `h1` de página y los títulos de modal van en **Title Case** (primera letra de cada palabra): `Customer Catalog`, no `Customer catalog`. Subtítulos en sentence case. El título de panel de tabla no fuerza mayúsculas.

**Botón primario:** clase `btn-primary` (fondo ink, texto `#F4F1E8`). Nunca `bg-ledger-ink` + `text-white`: el remap Ledger convierte `.text-white` en tinta y el label desaparece sobre el botón negro. **Secundario:** `btn-secondary` (superficie blanca, borde `ledger-rule`).

---

## 2. Jerarquía de títulos

### 2.1 Encabezado de módulo (`ModulePageHeader`)

| Pieza | Estilo |
|-------|--------|
| Kicker | Inter 11 px, medium, mayúsculas, tracking amplio, `ledger-ink-3` |
| `h1` | Serif 30 px, peso 400, `ledger-ink` |
| Subtítulo | 13 px, `ledger-ink-2` |
| Separador | `border-b border-ledger-rule pb-6 mb-8` |

### 2.2 Título de sección (`KpiSectionTitle`)

| Pieza | Estilo |
|-------|--------|
| Regla | `border-t-2 border-ledger-ink pt-3` |
| `h2` | Serif 20 px, peso 400, `ledger-ink` |
| “Updated …” | 10 px, `ledger-ink-3` |
| Refresh | borde `ledger-rule`, texto `ledger-ink-2`, radio 6 px |

Copy de secciones de Finances (EN, tal cual en i18n): Budget Compliance, Monthly Accumulated (YTD), Commercial Performance YTD, New Customers, Customers, Quotes.

### 2.3 Filtros

Barra sin tarjeta: regla superior 2 px `ledger-ink`, inferior 1 px `ledger-rule`. Título con icono `Filter`. Select blanco, borde `ledger-rule`, radio 6 px, texto `ledger-ink`.

### 2.4 Alertas y carga

| Tipo | Estilo |
|------|--------|
| Spinner | borde `ledger-ink` |
| Error | panel `neg-bg`, borde y texto `ledger-neg` |
| Reintentar | fondo `ledger-ink`, texto `#F4F1E8` |
| Empty | borde discontinuo `ledger-rule` sobre paper |
| Refetch | el bloque baja de opacidad; los datos no se recalculan en el cliente |

---

## 3. Receta

1. Frame con `ModulePageHeader`.
2. Secciones con `KpiSectionTitle`.
3. Charts con [graphs-ui.md](graphs-ui.md). Cards con [cards-ui.md](cards-ui.md). Tablas con [tables-ui.md](tables-ui.md).
4. No usar degradados oscuros, `glass-card` como superficie de KPI, ni texto `#FDD402` sobre fondo claro.
