# Landing (página pública antes del login)

Página principal en `/`: presenta la plataforma, muestra una vista previa de la analítica de cada módulo y da acceso al login y a Quotes. Es solo **Next.js** (no tiene endpoints propios ni consulta la API para pintarse).

## Composición

`web/src/app/page.tsx` arma la página en este orden:

| # | Sección | Componente | Ancla |
|---|---------|------------|-------|
| 1 | Encabezado fijo (logo, navegación, idioma, Sign In) | `components/Header.tsx` | — |
| 2 | Hero oscuro + cifras | `components/Hero.tsx` | `#inicio` |
| 3 | Vista previa del tablero de Finances | `components/landing/PlatformPreview.tsx` | — |
| 4 | Módulos con mini-analítica | `components/landing/ModulesShowcase.tsx` | `#plataforma` |
| 5 | Capacidades | `components/Features.tsx` | `#capacidades` |
| 6 | Integraciones | `components/Integrations.tsx` | `#integraciones` |
| 7 | Beneficios | `components/Benefits.tsx` | `#beneficios` |
| 8 | Franja de cierre (Sign In / Get a quote) | `components/landing/CtaBand.tsx` | — |
| 9 | Pie | `components/Footer.tsx` | `#contacto` |

Las anclas `#inicio`, `#plataforma`, `#integraciones`, `#beneficios` y `#contacto` son las que usa la navegación del encabezado; no renombrarlas sin actualizar `Header.tsx`.

## Diseño

- **Estructura:** encabezado y hero en oscuro (`#141414`) con acento amarillo de marca; el resto en claro sobre papel (`#FAF8F4`); beneficios y pie vuelven al oscuro.
- **Tokens:** la página usa los colores `ledger-*` de Tailwind. Las variables CSS se definen en `globals.css` bajo la clase **`.qct-public`**, que `page.tsx` pone en `<main>`.
- **`.qct-public` vs `[data-theme="ledger"]`:** `.qct-public` solo declara los tokens. `[data-theme="ledger"]` (plataforma tras el login) además remapea clases oscuras (`text-white`, `bg-quick-black`…). No usar `data-theme="ledger"` en la landing: rompería el hero, los beneficios y el pie oscuros.
- **Tipografía:** títulos en `font-serif` (Source Serif 4, cargada en `app/layout.tsx`); cifras y texto en Inter.

## Hover de las tarjetas

| Sección | Efecto |
|---------|--------|
| Cifras del hero | `scale-105`, borde amarillo tenue y fondo más claro |
| Módulos | Se eleva (`-translate-y-1.5`), anillo amarillo de 2px, la miniatura pasa a fondo blanco, el icono y "Open module" se vuelven amarillos |
| Capacidades | Se eleva, borde y sombra amarilla, el icono se rellena de amarillo |
| Integraciones | Borde amarillo, el logo crece (`scale-110`) y aparece el check |
| Beneficios | Borde amarillo y el círculo decorativo crece (`scale-150`) |

Todos usan clases `group` / `group-hover:` de Tailwind con `transition duration-300`; no hay JavaScript de animación.

## Tarjetas de módulo

Definidas en el arreglo `MODULES` de `ModulesShowcase.tsx`:

| Clave | Módulo | Destino | Miniatura |
|-------|--------|---------|-----------|
| `kpi` | Customer KPI | `/platform/customer-kpi/inbound` | 3 indicadores + barras con línea de On Time |
| `finances` | Finances | `/platform/finances/dashboard` | 3 indicadores + tabla de cumplimiento por BL |
| `commercial` | Commercial | `/platform/commercial` | 3 indicadores + ranking por comercial |
| `warehouse` | Warehouse | `/platform/operational-overview` | 3 indicadores + distribución por estado + órdenes con prioridad |
| `transport` | Transport | `/platform/brokerage` | 3 indicadores + mapa de teselas por estado |
| `rates` | Rates | `/platform/rates` | 3 indicadores + tabla de tarifas |

- **Los datos de las miniaturas y de `PlatformPreview` son de muestra y están fijos en el código.** No llaman a la API y no deben reemplazarse por datos reales: la página es pública.
- **Clic sin sesión:** se cancela la navegación y se abre el modal de login. Con sesión, navega al módulo.

## Abrir el login desde otras secciones

`Header.tsx` es el dueño del `LoginModal` y exporta `OPEN_LOGIN_EVENT` (`"qct:open-login"`). Cualquier componente de la landing lo abre con:

```ts
window.dispatchEvent(new Event(OPEN_LOGIN_EVENT));
```

Lo usan `ModulesShowcase` (tarjetas) y `CtaBand` (botón Sign In). Con sesión iniciada, `CtaBand` muestra el enlace al Dashboard en lugar del botón.

## Textos (i18n)

Todo el texto visible sale de `web/src/i18n/translations.ts`, en español e inglés:

| Bloque | Uso |
|--------|-----|
| `nav.*`, `hero.*`, `features.*`, `integrations.*`, `benefits.*`, `footer.*` | Existentes; se conservaron sin cambios |
| `landing.preview.label` | Texto alternativo de la vista previa |
| `landing.modules.*` | Nombre, fuente y descripción de cada módulo; "Open module" |
| `landing.capabilities.*` | Etiqueta y subtítulo de Capacidades |
| `landing.benefits.subtitle` | Subtítulo de Beneficios |
| `landing.cta.*` | Franja de cierre |

Las etiquetas dentro de las miniaturas (por ejemplo "TOTAL BUDGET") están en inglés fijo, igual que en los tableros reales.

## Cómo agregar un módulo a la landing

1. Añadir el bloque `landing.modules.items.<clave>` (`name`, `source`, `description`) en **es** y **en**.
2. Crear su miniatura como componente en `ModulesShowcase.tsx` con datos de muestra.
3. Agregar la entrada a `MODULES` con icono de `lucide-react`, ruta y miniatura.

## Relación con otros módulos

- **Quotes:** el encabezado y la franja de cierre enlazan a `/quotes` — ver [Quotes.md](Quotes.md).
- **Plataforma:** tras el login el usuario entra a `/platform`, que usa el tema Ledger completo (`AppShell`).
