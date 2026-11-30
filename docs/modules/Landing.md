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
| Servicios y mapas de Transporte | `model/service-maps.ts` y `model/us-outline.ts` |
| Cifras 85%, ∞, SOC2, 360° y 10+ | `model/pending-figures.ts` |
| Textos visibles | `landing.stage.*` y `landing.chrome.*` en `translations.ts` |

Líderes actuales: Plataforma y Agentes IA, Brayan León; Almacén y Customer KPI, Alfonso Cruz; Finanzas, Yesnery Herrera; Comercial, Mauricio Castro; Transporte, Santiago Dossman.

## Transporte

Cinco servicios, en este orden: Local, FTL, LTL, Drayage y Cross-border. Cada uno tiene un tipo de mapa en `service-maps.ts`:

| Servicio | Tipo | Marco |
|----------|------|-------|
| Local | `hub` — curvas desde Medley | `fl` |
| FTL | `hub` — las cuatro rutas del noreste en amarillo continuo; el resto, curva clara punteada | `us` |
| LTL | `multiStop` — cada ruta sale de Medley y une las paradas en orden, en una sola curva | `us` |
| Drayage | `ports` — puertos y curva corta al punto interior; sin Medley y sin puntos en movimiento. Anchorage y Honolulu van en un recuadro, cada uno con su punto de puerto | `us` |
| Cross-border | `crossing` — curva punteada de Medley al cruce y curva amarilla del cruce al destino. El cruce es un rombo amarillo | `na` |

El componente elige el dibujo por `pattern.kind`. Las rutas son curvas (`curvedSegment`). Las coordenadas salen de los insumos de la fase y no se cargan en tiempo de ejecución. El comentario del modelo deja las ciudades, paradas, puertos y cruces pendientes de validar con Transporte. La leyenda dibuja el símbolo junto al texto: punto amarillo, línea amarilla, anillo, cuadro, punto blanco o rombo. Solo Nueva York / Nueva Jersey tiene una posición distinta en español.

## Puntos del lienzo

El lienzo usa 2168 partículas (`LOGO_DOTS.length`). No se sube ese límite. El título medido más grande cabe junto con el mapa de cada marco:

| Marco | Límites `[oeste, este, sur, norte]` | Paso lat / lon | Ancho útil | Origen horizontal |
|-------|--------------------------------------|----------------|------------|-------------------|
| `fl` | `[-87.7, -79.8, 24.4, 31.1]` | 0.10 / 0.112 | 680, centrado | centrado |
| `us` | `[-125, -66.5, 24.3, 49.6]` | 0.70 / 0.88 | 612 | 4 |
| `na` | `[-131, -59, 14, 57.5]` | 0.98 / 1.20 | 680, centrado | centrado |

`fl` usa solo el anillo de Florida. `us` usa todos los anillos de `us-outline.ts`. `na` suma esos anillos con los contornos de Canadá y México. Los puntos del mapa van en tono blanco y opacidad 0.36. Solo los puntos del título son amarillos.

## Vistas de ejemplo

Almacén, en orden: ASN de entrada, Picking, Salidas, Muelles e Inventario. La imagen de Inventario ya incluye la vista 3D. La landing no tiene recorrido 3D propio; el mapa 3D de la plataforma sigue en `features/storage-map/`.

Finanzas, en orden: Tablero, Proyecciones, Cumplimiento de presupuesto, YTD por línea de negocio y Facturación. La dirección `finances/dashboard?tab=projections` solo aparece en la barra del ejemplo.

Integraciones muestra seis tarjetas del mismo estilo: QuickApp, Primus, Mintsoft, QuickBooks, Bigin CRM y API a la medida. QuickApp cubre local y drayage.

La sección de agentes es una demostración. El primero es el Agente de cotización, con un ejemplo por servicio (Local, FTL, LTL, Drayage, Cross-border y Almacenamiento). Empieza en Drayage. No llama a la API.

## Pendientes por validar

- Ciudades, paradas, puertos, cruces y los ejemplos del agente de cotización. El comentario de `service-maps.ts` lo deja explícito.
- Cifras 85%, SOC2, ∞ y 10+ en `model/pending-figures.ts`, con el mismo comentario. 360° está en ese archivo para cambiar las tarjetas juntas.
- Las seis ilustraciones nuevas (`wh_inbound_asn.jpg`, `wh_picking.jpg`, `wh_outbound.jpg`, `wh_doors.jpg`, `wh_inventory.jpg` y `fin_projections.jpg`) usan datos ficticios y están en inglés para ambos idiomas. Hay que reemplazarlas por capturas reales sin datos internos. El resto de `views/` y `finanzas.jpg` también siguen pendientes. La lista está al inicio de `model/module-views.ts`.
- La cotización pública muestra y guarda los mismos campos que hoy: empresa, cliente no catalogado y BDM, correo de la empresa, correo interno del preparador, asunto, teléfono, fechas, ruta, servicio, equipo, tarifa, carga, precio disponible en drayage, costo, valor de venta, estado y número de servicio cuando queda ganada. No se ocultaron.

## Diseño e interacción

- Tema `data-theme="grafito"`. La plataforma usa `data-theme="cabina"`.
- Un solo canvas. En la portada forma el logo; en cada sección, la palabra corta; en Transporte, también el mapa. Con `prefers-reduced-motion` no hay animación: el lienzo dibuja un solo cuadro al iniciar, al cambiar de sección o de mapa, al desplazar, al cambiar el tamaño y al volver a la pestaña. Si el título sale de la pantalla, el lienzo se limpia. El logo solo queda en la portada.
- En escritorio de más de 1100 px y puntero fino, la rueda, las flechas, Av Pág, Re Pág, espacio, Inicio y Fin saltan a la sección completa. En táctil y en pantallas estrechas el scroll es el del navegador y las listas de vistas se desplazan a lo ancho.
- El idioma del documento lo escribe `LanguageProvider`. En `/`, título, descripción y Open Graph salen de `meta.*` (inglés en el HTML inicial; español al cambiar el idioma).

## Acceso

`PublicTopBar` monta `LoginModal` desde `web/src/features/auth/` y escucha `OPEN_LOGIN_EVENT` (`qct:open-login`), definido en `features/landing/model/open-login.ts`. `/quotes` usa `QuotePageHeader` en `features/quotes/components/`. La creación de contraseña es `SetupPasswordPage` en `features/auth/`. El idioma de la barra oscura es `web/src/shared/ui/language-switcher.tsx`.
