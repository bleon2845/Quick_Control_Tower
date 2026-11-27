# Landing (página pública antes del login)

Página principal en `/`. Presenta la plataforma, muestra vistas de ejemplo de cada módulo y abre el acceso y la cotización pública. Es Next.js: no tiene endpoints propios. La cotización y el acceso llaman a la API existente.

## Estructura

`web/src/features/landing/`

| Carpeta | Contenido |
|---------|-----------|
| `components/` | Secciones, barra, pie, menú, riel, lienzo de puntos, cotización flotante y metadatos del documento |
| `hooks/` | `useDotScenes.ts` (escenas del lienzo) y `useSectionPaging.ts` (salto de sección) |
| `model/` | Mapas de transporte, vistas de módulo, cifras por validar, formas de puntos, logo y menú |
| `index.ts` | Exporta las secciones que compone `page.tsx` |

`web/src/features/quotes/`

| Archivo | Contenido |
|---------|-----------|
| `quote-session.tsx` | Estado del diálogo, `QuoteSessionProvider` y `QuoteOverlay` |
| `QuoteView.tsx` | Diálogo de cotización sobre el formulario público existente |

El formulario público está en `web/src/features/quotes/components/QuoteRequestForm.tsx` (`GrafitoQuoteRequest`). `/quotes` lo monta con `QuotePageHeader`. La variante de plataforma es `CabinaQuoteRequest`. El acceso está en `web/src/features/auth/`.

## Secciones, en orden

`web/src/app/page.tsx` solo compone:

| # | Sección | Componente | Ancla |
|---|---------|------------|-------|
| 1 | Barra (logo, módulos, idioma, Sign In, Get a Quote) | `PublicTopBar.tsx` | — |
| 2 | Lienzo, paginación y riel | `LandingFrame.tsx` | — |
| 3 | Portada | `Hero.tsx` | `#inicio` |
| 4 | Plataforma | `PlatformSection.tsx` | `#plataforma` |
| 5 | Integraciones | `IntegrationsSection.tsx` | `#integ` |
| 6 | Beneficios | `BenefitsSection.tsx` | `#benef` |
| 7 | Índice de módulos | `ModulesGrid.tsx` | `#modulos` |
| 8 | Almacén, Customer KPI, Finanzas y Comercial | `ModuleSection.tsx` | `#m-wh`, `#m-kpi`, `#m-fin`, `#m-com` |
| 9 | Transporte | `TransportationSection.tsx` | `#red` |
| 10 | Agentes IA | `AgentsSection.tsx` | `#agentes` |
| 11 | Equipo | `TeamSection.tsx` | `#equipo` |
| 12 | Pie | `PublicFooter.tsx` | — |
| 13 | Botón flotante y diálogo de cotización | `QuoteFab.tsx`, `QuoteOverlay` | `#quote` |

## Cómo agregar una sección

1. Crear el componente en `features/landing/components/` con `id` y `data-page-section`. Si los puntos deben formar una palabra, agregar `data-landing-scene="word"` y un hijo `[data-dot-anchor]` con `data-word`.
2. Componerlo dentro de `LandingFrame` en `page.tsx`.
3. Agregar la parada en `STOPS` de `SectionRail.tsx`. El riel agrupa `#m-wh`, `#m-kpi`, `#m-fin` y `#m-com` bajo Módulos. `useSectionPaging` toma sola cada `data-page-section`.
4. Registrar la palabra y la etiqueta del riel en `landing.stage.words` y `landing.stage.rail`, en español y en inglés, dentro de `web/src/i18n/translations.ts`. El lienzo descubre la escena por `data-landing-scene`; no hay una lista aparte de escenas.

## Dónde se cambia cada cosa

| Qué | Dónde |
|-----|--------|
| Vistas de ejemplo | `model/module-views.ts`. Las de Plataforma están en `PlatformSection.tsx`. |
| Líderes de sección y del equipo | Nombres y roles en `landing.stage` de `translations.ts`. Fotos en `model/module-views.ts` (`MODULE_OWNERS`) y en `TeamSection.tsx`. |
| Servicios y ciudades de Transporte | `model/service-maps.ts` |
| Cifras 85%, ∞, SOC2, 360° y 10+ | `model/pending-figures.ts` |
| Textos visibles | `landing.stage.*` y `landing.chrome.*` en `translations.ts` |

Líderes actuales: Plataforma y Agentes IA, Brayan León; Almacén y Customer KPI, Alfonso Cruz; Finanzas, Yesnery Herrera; Comercial, Mauricio Castro; Transporte, Santiago Dossman.

## Pendientes por validar

- Ciudades de FTL y cross-border en `model/service-maps.ts`. El comentario del modelo dice que están por validar.
- Cifras 85%, SOC2, ∞ y 10+ en `model/pending-figures.ts`, con el mismo comentario. 360° está en ese archivo para cambiar las tarjetas juntas.
- Capturas de `web/public/images/landing/views/`: hay que reemplazarlas por capturas reales sin datos internos. La lista y la vista que representa cada archivo están al inicio de `model/module-views.ts`. El tablero de Finanzas usa `finanzas.jpg`, fuera de `views/`.
- La cotización pública muestra y guarda los mismos campos que hoy: empresa, cliente no catalogado y BDM, correo de la empresa, correo interno del preparador, asunto, teléfono, fechas, ruta, servicio, equipo, tarifa, carga, precio disponible en drayage, costo, valor de venta, estado y número de servicio cuando queda ganada. No se ocultaron.

## Diseño e interacción

- Tema `data-theme="grafito"`. La plataforma usa `data-theme="cabina"`.
- Un solo canvas. En la portada forma el logo; en cada sección, la palabra corta; en Transporte, también el mapa. Con `prefers-reduced-motion` el logo y los títulos quedan estáticos.
- En escritorio de más de 1100 px y puntero fino, la rueda, las flechas, Av Pág, Re Pág, espacio, Inicio y Fin saltan a la sección completa. En táctil y en pantallas estrechas el scroll es el del navegador y las listas de vistas se desplazan a lo ancho.
- El idioma del documento lo escribe `LanguageProvider`. En `/`, título, descripción y Open Graph salen de `meta.*` (inglés en el HTML inicial; español al cambiar el idioma).

## Acceso

`PublicTopBar` monta `LoginModal` desde `web/src/features/auth/` y escucha `OPEN_LOGIN_EVENT` (`qct:open-login`), definido en `features/landing/model/open-login.ts`. `/quotes` usa `QuotePageHeader` en `features/quotes/components/`. La creación de contraseña es `SetupPasswordPage` en `features/auth/`. El idioma de la barra oscura es `web/src/shared/ui/language-switcher.tsx`.
