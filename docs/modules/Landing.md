# Landing (página pública antes del login)

Página principal en `/`. Presenta los servicios, la plataforma y el equipo, y abre el acceso y la cotización pública. Es Next.js: no tiene endpoints propios. La cotización y el acceso llaman a la API existente.

## Estructura

`web/src/features/landing/`

| Carpeta | Contenido |
|---------|-----------|
| `components/` | Secciones, barra, pie, menú, riel, lienzo de puntos, cotización flotante y metadatos del documento |
| `hooks/` | `useDotScenes.ts` (escenas del lienzo), `useAutoAdvance.ts` (avance de vistas) y `useMaxWidth.ts` |
| `model/` | Mapas de transporte, nombres cortos del mapa en celular, evento para elegir servicio, vistas de módulo, formas de puntos, logo y menú |
| `index.ts` | Exporta las secciones que compone `LandingPage.tsx` |

`web/src/features/quotes/`

| Archivo | Contenido |
|---------|-----------|
| `quote-session.tsx` | Estado del diálogo, `QuoteSessionProvider` y `QuoteOverlay` |
| `QuoteView.tsx` | Diálogo de cotización sobre el formulario público existente |

El formulario público está en `web/src/features/quotes/components/QuoteRequestForm.tsx` (`GrafitoQuoteRequest`). `/quotes` lo monta con `QuotePageHeader`. La variante de plataforma es `CabinaQuoteRequest`. El acceso está en `web/src/features/auth/`.

## Secciones, en orden

`web/src/features/landing/LandingPage.tsx` compone la página. `app/page.tsx` (`/`) y `app/es/page.tsx` (`/es`) usan ese mismo componente:

| # | Sección | Componente | Ancla |
|---|---------|------------|-------|
| 1 | Barra (logo, Servicios, Plataforma, Agentes IA, Equipo, Preguntas, idioma, acceso y Cotizar) | `PublicTopBar.tsx` | — |
| 2 | Lienzo, paginación, riel y botón flotante | `LandingFrame.tsx` | — |
| 3 | Portada | `Hero.tsx` | `#inicio` |
| 4 | Ecosistema | `EcosystemSection.tsx` | `#ecosistema` |
| 5 | Transporte | `TransportationSection.tsx` | `#red` |
| 6 | Almacén | `ModuleSection.tsx` | `#m-wh` |
| 7 | Beneficios | `BenefitsSection.tsx` | `#benef` |
| 8 | Plataforma, con los seis enlaces de módulo | `PlatformSection.tsx` | `#plataforma`, `#modulos` |
| 9 | KPI de clientes | `ModuleSection.tsx` | `#m-kpi` |
| 10 | Finanzas | `ModuleSection.tsx` | `#m-fin` |
| 11 | Comercial | `ModuleSection.tsx` | `#m-com` |
| 12 | Agentes IA | `AgentsSection.tsx` | `#agentes` |
| 13 | Integraciones | `IntegrationsSection.tsx` | `#integ` |
| 14 | Equipo | `TeamSection.tsx` | `#equipo` |
| 15 | Preguntas frecuentes | `FaqSection.tsx` | `#preguntas` |
| 16 | Pie | `PublicFooter.tsx` | `#contacto` |
| 17 | Diálogo de cotización | `QuoteOverlay` | `#quote` |

El botón flotante vive dentro de `LandingFrame`, al mismo nivel que el riel. No está dentro del contenedor `relative z-[1]`. Aparece desde 561 px, después de salir de la portada, y se oculta en la portada, en Plataforma y a 560 px o menos. La cotización solo se abre desde Cotizar de la barra y desde ese botón.

Hasta 1023 px la barra muestra el logo, Cotizar y el botón del menú. El mismo límite abre el menú. Dentro van los enlaces, Plataforma, el idioma y el acceso.

## Cómo agregar una sección

1. Crear el componente en `features/landing/components/` con `id`. Si los puntos deben formar una palabra, agregar `data-landing-scene="word"` y un hijo `[data-dot-anchor]` con `data-word`.
2. Componerlo dentro de `LandingFrame` en `LandingPage.tsx`, dentro de `<main id="contenido">`.
3. Agregar la parada en `STOPS` de `SectionRail.tsx`. KPI, Finanzas y Comercial activan la parada de Plataforma. Almacén tiene su propia parada. El enlace usa `href="#id"` y el navegador actualiza el hash.
4. Registrar la palabra y la etiqueta del riel en `landing.stage.words` y `landing.stage.rail`, en español y en inglés, dentro de `web/src/i18n/translations.ts`. El lienzo descubre la escena por `data-landing-scene`; no hay una lista aparte de escenas.

## Dónde se cambia cada cosa

| Qué | Dónde |
|-----|--------|
| Vistas de ejemplo | `model/module-views.ts`. Las de Plataforma están en `PlatformSection.tsx`. |
| Elegir un servicio desde la portada o el pie | `model/select-service.ts`. `TransportationSection` escucha el evento y detiene el cambio automático. |
| Nombres del mapa en celular | `model/mobile-maps.ts`. A 560 px o menos el mapa usa esos nombres, `fontSize` 29 y el mismo `viewBox` 720 × 470. |
| Líderes de sección y del equipo | Nombres y roles en `landing.stage` de `translations.ts`. Fotos en `model/module-views.ts` (`MODULE_OWNERS`) y en `TeamSection.tsx`. |
| Servicios y mapas de Transporte | `model/service-maps.ts` y `model/us-outline.ts` |
| Textos visibles | `landing.stage.*` y `landing.chrome.*` en `translations.ts` |

Líderes actuales: Agentes IA, Brayan León; Almacén y Customer KPI, Alfonso Cruz; Finanzas, Yesnery Herrera; Comercial, Mauricio Castro; Transporte, Santiago Dossman. Son las mismas siete personas del equipo. Plataforma no muestra una tarjeta de líder.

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

En escritorio se conservan todos los nombres del mapa. A 560 px o menos solo se muestran los nombres de `mobile-maps.ts`, sin líneas guía, y la descripción del servicio elegido aparece una vez debajo del panel. El `viewBox` no se recorta. La lista para lectores de pantalla sigue completa y Drayage conserva 30 puertos.

## Puntos del lienzo

El lienzo usa 2168 partículas (`LOGO_DOTS.length`). No se sube ese límite. El título medido más grande cabe junto con el mapa de cada marco:

| Marco | Límites `[oeste, este, sur, norte]` | Paso lat / lon | Ancho útil | Origen horizontal |
|-------|--------------------------------------|----------------|------------|-------------------|
| `fl` | `[-87.7, -79.8, 24.4, 31.1]` | 0.10 / 0.112 | 680, centrado | centrado |
| `us` | `[-125, -66.5, 24.3, 49.6]` | 0.70 / 0.88 | 612 | 4 |
| `na` | `[-131, -59, 14, 57.5]` | 0.98 / 1.20 | 680, centrado | centrado |

`fl` usa solo el anillo de Florida. `us` usa todos los anillos de `us-outline.ts`. `na` suma esos anillos con los contornos de Canadá y México. Los puntos del mapa van en tono blanco y opacidad 0.36. Solo los puntos del título son amarillos. Ecosistema usa la palabra Ecosystem / Ecosistema. Preguntas usa FAQ / Preguntas.

## Vistas de ejemplo

Las 20 imágenes de `web/public/images/landing/views/` son ilustraciones en inglés para ambos idiomas. Mantienen el aviso «Example data / Datos de ejemplo» y hay que reemplazarlas por capturas reales. La lista está al inicio de `model/module-views.ts`.

Almacén, en orden: ASN de entrada, Picking, Salidas, Muelles e Inventario. La landing no tiene recorrido 3D propio.

Finanzas, en orden: Tablero (`fin_dashboard.jpg`), Proyecciones, Cumplimiento de presupuesto, YTD por línea de negocio y Facturación. La dirección `finances/dashboard?tab=projections` solo aparece en la barra del ejemplo.

Integraciones muestra seis tarjetas del mismo estilo: QuickApp, Primus, Mintsoft, QuickBooks, Bigin CRM y API a la medida. QuickApp cubre local y drayage. Es la única sección que nombra esos sistemas.

Agentes IA es una explicación fija. No simula un agente, no cambia de ejemplo y no llama a la API. Describe que la IA puede preparar trabajo repetitivo y que una persona revisa y decide.

## Pendientes por validar

- Ciudades, paradas, puertos y cruces. El comentario de `service-maps.ts` lo deja explícito.
- Confirmar qué clientes reciben el informe mensual de servicio que menciona Beneficios.
- La dirección, el correo, el teléfono y el código postal del pie. El pie muestra la dirección y el correo que están en la página. No inventa teléfono ni código postal.
- Las 20 ilustraciones de `views/` usan datos ficticios y están en inglés para ambos idiomas. Hay que reemplazarlas por capturas reales.
- La sección de preguntas no se puede publicar hasta terminar la fase 5.
- La cotización pública muestra y guarda los mismos campos que hoy: empresa, cliente no catalogado y BDM, correo de la empresa, correo interno del preparador, asunto, teléfono, fechas, ruta, servicio, equipo, tarifa, carga, precio disponible en drayage, costo, valor de venta, estado y número de servicio cuando queda ganada. No se ocultaron.

## Diseño e interacción

- Tema `data-theme="grafito"`. La plataforma usa `data-theme="cabina"`.
- La portada reserva el logo con `padding-top: calc(30svh + min(13svh, 7.82vw, 145px) + 28px)` y deja 32 px bajo los botones. Así el título queda entre 24 y 48 px debajo del logo y la línea de servicios no toca los botones. La portada sigue midiendo 900 px a 1440 × 900.
- Por debajo de 1101 px, las 12 secciones que siguen a la portada usan 96 px de relleno superior. Desde 1101 px usan 88 px. El área `data-dot-anchor` empieza al menos a 80 px del borde de la sección, para que la barra fija no tape el título. En Transporte, desde 1101 px el relleno es 88 px arriba y 32 px abajo.
- Un solo canvas. En la portada forma el logo; en cada sección, la palabra corta; en Transporte, también el mapa. Los puntos que no forman el logo, un título o un mapa quedan libres: suben por toda la pantalla, detrás del contenido, con radio de 1,1 px y opacidad de 0,16. Si salen por un borde, vuelven por el opuesto y no se dibuja una línea entre los dos extremos. Al cambiar de sección vuelan por detrás de los textos mientras forman el nuevo título; pueden verse más fuertes un momento y es intencional. La velocidad está escrita para 60 cuadros por segundo: el motor avanza según el tiempo que pasó y, si pasó más de un cuadro, divide el movimiento en pasos cortos. Así no se vuelve más lenta solo porque el equipo dibuje menos cuadros. Al cambiar el mapa dentro de Transporte, los puntos del mapa responden más rápido y los del título se quedan en su lugar. FTL, LTL y Drayage usan el mismo mapa, así que no se vuelve a formar. No se debe usar `clip()` en este lienzo. Con dos áreas, como el título y el mapa, el recorte baja la animación a pocos cuadros por segundo. Con `prefers-reduced-motion` no hay animación ni puntos libres: el lienzo dibuja un solo cuadro al iniciar, al cambiar de sección o de mapa, al desplazar, al cambiar el tamaño y al volver a la pestaña. El logo solo queda en la portada.
- En un teléfono o con puntero grueso, el lienzo deja de animar cuando todos los puntos llegaron, y como máximo 4 segundos después del último cambio. Antes de parar dibuja la forma final. Los puntos libres quedan quietos y visibles. Vuelve a dibujar al cambiar de sección, de mapa, de idioma o de tamaño, al desplazar y al volver a la pestaña. En escritorio los puntos siguen reaccionando al puntero.
- La página se desplaza como una página normal: rueda, trackpad, flechas, espacio, Av Pág, Re Pág, Inicio y Fin. La barra lateral y los enlaces saltan a la sección y actualizan el hash. Atrás y Adelante usan ese hash. `#modulos` tiene 96 px de margen de desplazamiento para que la barra no tape el destino. Con `prefers-reduced-motion` el desplazamiento es instantáneo.
- El control Pausar animaciones / Reanudar animaciones está en la portada, en Transporte, en Integraciones y junto a «Datos de ejemplo». No se guarda. Pausa el avance, las barras, los puntos del mapa, los de Integraciones y el lienzo. Los puntos libres siguen visibles, pero quietos. Si cambia la sección durante la pausa, los que pierden su destino se reparten por la pantalla y no queda una copia del logo o del título anterior. Las rutas, los lugares, el logo, los títulos y los mapas siguen visibles. Al reanudar no vuelve a la primera vista. El mouse y el foco se controlan por separado: un grupo solo sigue avanzando cuando ninguno de los dos está dentro. Si se reanuda con el botón dentro de ese grupo, ese grupo espera y los demás continúan. Con `prefers-reduced-motion` el control no se muestra. El título, el texto y los botones de la portada se ven en el primer pintado, sin esperar al logo. Desde 1241 px la portada reserva espacio a la derecha del botón de pausa. Los nombres del riel aparecen con el mouse y el teclado, pero no reciben clics ni ensanchan el enlace.
- Sobre fondos claros, el foco de la pausa en «Datos de ejemplo» y el de los enlaces del menú de Plataforma usan `#0e1013`. Sobre fondos oscuros el foco sigue en `#fdd402`. El contorno externo de un panel claro se ve sobre el fondo oscuro y permanece en amarillo. La regla general de foco no cambia, porque también cubre el cotizador y el acceso.
- Las listas de vistas y de servicios son pestañas. Las flechas, Inicio y Fin eligen la opción y no mueven la página. El avance automático no mueve el foco ni se anuncia. Las imágenes de las vistas usan `next/image`: solo la seleccionada, la anterior hasta que carga la nueva, y la siguiente solo si el grupo está cerca, la pestaña está visible y no hay ahorro de datos. El logo de la barra es la única imagen prioritaria. El objetivo de laboratorio, que no reemplaza la medición con visitantes reales de la fase 4, es LCP de 2,5 s o menos en un teléfono lento, 1 s o menos en escritorio, CLS de 0,1 o menos y 150 KB o menos de imágenes al abrir.
- En `/` y `/es` el idioma sale de la ruta de Next (`usePathname`). No se guarda en otro estado ni se intercepta `popstate`, para que Next y la página sigan en la misma URL. El HTML inicial ya sale en ese idioma y `LanguageProvider` no cambia `qct-locale` solo por visitarlas. Elegir idioma guarda la preferencia y usa `history.pushState`, así que se conservan la posición, la pausa, el servicio, los diálogos y lo escrito. Atrás y Adelante hacen coincidir el idioma con la URL. En el resto de rutas sigue valiendo el idioma guardado y la URL no cambia. `/es` corrige `document.documentElement.lang` con un script fijo antes de pintar. Un enlace con `#` crea una entrada de historial con `history.state === null`, y Next la ignora al volver. Después de cada `hashchange` en `/` o `/es`, si el estado es `null`, se registra esa entrada con `replaceState` para que Atrás y Adelante puedan regresar.

## Acceso

`PublicTopBar` monta `LoginModal` desde `web/src/features/auth/` y escucha `OPEN_LOGIN_EVENT` (`qct:open-login`), definido en `features/landing/model/open-login.ts`. El acceso usa su propio título, `login.headline`: «The Control Tower for the Entire Operation» / «La Torre de Control de Toda la Operación». La portada conserva `landing.stage.hero.title`. `/quotes` usa `QuotePageHeader` en `features/quotes/components/`. La creación de contraseña es `SetupPasswordPage` en `features/auth/`. El idioma de la barra oscura es `web/src/shared/ui/language-switcher.tsx`. En `/` y `/es`, los controles de idioma de la barra, el menú, el pie y el acceso son enlaces a `/` y `/es`. En otras rutas, `PublicLanguageSwitcher` sigue siendo botones.

## Buscadores

El origen canónico es `https://tower.quick.us` (`web/src/shared/config/site.ts`). `/` y `/es` tienen título, descripción, canónica, `hreflang` (`en`, `es`, `x-default`), Open Graph y Twitter en el HTML inicial. Las imágenes para compartir son `og-en.jpg` y `og-es.jpg` (1200 × 630) en `web/public/images/landing/`. `app/icon.png` (192 × 192) y `app/apple-icon.png` (180 × 180) reemplazan el logo horizontal como icono. `logo-claro.png` sigue en la página. El JSON-LD es solo `Organization` y `WebSite`. `robots.ts` y `sitemap.ts` viven en `web/src/app/`. Una ruta que no existe, incluida `/es/otra-pagina`, responde 404. `/es/` redirige a `/es`.

`tower.quick.us` explica la torre de control. `quick.us` tiene las páginas completas de servicios. No se copia el contenido de un sitio en el otro. Después de publicar, hay que confirmar el dominio en Search Console, enviar el sitemap y validar la página. Esos pasos no se ejecutan desde aquí.

## Medición

La medición está apagada hasta que existan un identificador `G-` válido y una página de privacidad `https` de `quick.us` o de un subdominio. El código está en `features/landing/analytics/`. No carga scripts de Google ni crea cookies de Google antes de aceptar. La respuesta se guarda solo como `granted` o `denied` en `qct-analytics-consent-v1`. Global Privacy Control deja la medición apagada. Los eventos permitidos son `page_view`, `quote_open`, `service_select`, `language_change`, `outbound_click` y `web_vital`. No se miden la plataforma, el acceso, `/auth`, `/dashboard`, `/quotes` ni el formulario. Si el documento se abrió fuera de `/` o `/es`, Google no se carga y no se envían eventos hasta la próxima carga completa: la CSP de las demás páginas no permite Google y se conserva al cambiar de ruta sin recargar. Al salir de la landing, al rechazar o al perder el permiso, las medidas `web_vital` se detienen hasta esa próxima carga. Los demás eventos pueden seguir si hay permiso y la carga original fue en `/` o `/es`. Un valor que no cambió no se vuelve a enviar. Al salir de `/` o `/es` sin recargar, `ga-disable-` queda en true antes de que `pushState` o `replaceState` cambien la URL. Con Atrás y Adelante se activa al recibir `popstate`, porque el navegador ya cambió la URL. Cómo activarla y qué desactivar en Google está en `DEPLOY.md`.

La fase 5 todavía tiene que proteger el cotizador, traducirlo, crear `/es/quotes`, quitar el `noindex` de las páginas públicas de cotización y medir el formulario sin datos personales.
