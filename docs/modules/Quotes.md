# Quotes (cotización pública de flete)

Formulario público en `/quotes`: cualquier visitante solicita una cotización de flete en tres pasos, sin cuenta. UI en **Next.js** y API en **FastAPI** (`/api/public-quotes/*`). La cotización queda vigente 72 horas.

## Archivos

| Capa | Archivo |
|------|---------|
| Ruta y metadatos | `web/src/app/quotes/page.tsx` |
| Formulario completo | `web/src/features/quotes/components/QuoteRequestForm.tsx` |
| Encabezado de `/quotes` | `web/src/features/quotes/components/QuotePageHeader.tsx` |
| Países y prefijos telefónicos | `web/src/features/quotes/model/phone-countries.ts` |
| Cliente HTTP | `web/src/lib/api.ts` (`apiListPublicQuoteStates`, `apiListPublicQuoteCities`, `apiListPublicQuoteZips`, `apiSubmitPublicQuote`) |
| Tipos | `web/src/types/public-quotes.ts` |
| Router API | `api/app/routers/public_quotes.py` |

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/public-quotes/locations/states` | Estados disponibles |
| `GET` | `/api/public-quotes/locations/cities` | Ciudades del estado elegido |
| `GET` | `/api/public-quotes/locations/zips` | Códigos postales de la ciudad elegida |
| `POST` | `/api/public-quotes` | Crea la cotización y devuelve número y vigencia |

Son públicos: no requieren sesión.

## Flujo

| Paso | Contenido | Para continuar |
|------|-----------|----------------|
| 1 · General details | Cliente (empresa, correo, teléfono) y contacto de pricing (nombre, correo, teléfono) | Todos los campos y un prefijo de país por teléfono |
| 2 · Route and service | Pickup y Delivery (estado → ciudad → ZIP), equipo y tipo de servicio | Origen y destino completos, equipo y servicio |
| 3 · Cargo specifications | Commodity, peso, dimensiones, empaque, cantidad y requisitos especiales | Habilita "Submit quote" en el panel lateral |

- **Delivery** se muestra solo cuando Pickup está completo; **equipo y servicio**, cuando Delivery está completo.
- **Dimensiones** son obligatorias para Dry Van 53', Flatbed y Step Deck.
- El panel **Your request** (amarillo) resume origen, destino y lo elegido, y contiene el botón de envío.
- Al enviar, la tarjeta de éxito muestra el número de cotización (con botón para copiarlo), la vigencia y el resumen.

El rediseño **no cambió** validaciones, estados, llamadas a la API ni textos: solo clases de estilo.

## Diseño

Mismo lenguaje visual que la [landing](Landing.md): encabezado oscuro (`QuotePageHeader.tsx`) y contenido claro.

- **Tokens:** el contenedor raíz lleva la clase `.qct-public` (tokens `--quote-*`, definidos en `globals.css`). La piel pública `[data-quote-skin="cabina"]` los pasa a Grafito. La piel de plataforma los reasigna a Cabina.
- **Superficies:** fondo papel con trama de puntos y un resplandor amarillo suave arriba; pasos en tarjetas blancas con borde `quote-rule`.
- **Tipografía:** título del paso y de cada tarjeta en `font-serif`; etiquetas en mayúsculas pequeñas `quote-ink-2`.
- **Campos:** `FIELD_CLASS` — fondo blanco, borde `quote-rule`, foco con borde tinta y anillo amarillo.
- **Botones:** `PRIMARY_BUTTON_CLASS` (tinta, texto crema) y `SECONDARY_BUTTON_CLASS` (blanco con borde). Ya no se usan `btn-primary` / `btn-secondary`, que están pensados para fondo oscuro.
- **Indicador de pasos (`StepNav`):** activo en amarillo, completado en tinta con check, pendiente con borde.
- **Asteriscos de obligatorio y errores:** `quote-neg`.
- **Ruta decorativa (`RouteBackdrop`):** línea punteada dorada a la derecha del título, visible solo desde `lg`.

### Hover

| Elemento | Efecto |
|----------|--------|
| Opciones de equipo, commodity y empaque (`OptionButton`) | Se eleva ligeramente, borde y anillo amarillo, sombra |
| Chips de servicio (`ChipButton`) | Borde y anillo amarillo |
| Opción seleccionada | Fondo amarillo con borde tinta (sin hover) |
| Botones | Primario oscurece; secundario pasa el borde a tinta |
| Países en el selector de teléfono | Fondo `quote-neutral-bg` |

## Resumen del mes en Transport

El panel de cotizaciones de flete calcula participación y embudo en `qct/modules/quotes/`. `TRANSPORT_PAYLOAD_VERSION` es `trend-funnel-1`. El resumen no tiene caché de JSON. Los campos nuevos (`pct`, `salePct`, `funnel`) se suman a `total`, `open` y los conteos.

## Tarea futura

Separar `QuoteRequestForm.tsx` en un hook de estado y dos presentaciones (pública y de plataforma) no entra en el cierre. El archivo sigue siendo una sola pieza a propósito.

Los enlaces del encabezado de `/quotes` apuntan a `/#integ`, `/#benef` y `/#contacto`. Siguen en inglés. La fase 5 creará `/es/quotes`, traducirá el formulario, quitará el `noindex` de las páginas públicas de cotización y definirá su medición sin datos personales. Hasta entonces `/quotes` y sus subrutas responden `X-Robots-Tag: noindex, nofollow`. Ese encabezado no protege los datos.

## Pendientes conocidos

- Los textos del formulario están fijos en inglés dentro de `PublicQuotePage.tsx`; no pasan por `translations.ts`.
- El placeholder "Select a country first" se corta en anchos medios del campo de teléfono.
