# Quotes (cotización de flete)

Hay dos formularios. El del cliente pide una cotización. El interno la crea o la edita con precio.

## Formulario del cliente

`/quotes` y la ventana de la landing (`/` y `/es`) muestran el formulario público. No pide cuenta. Company Name se escribe a mano. Company Email y Your Email son campos de tipo email: el primero es el correo de la empresa y el segundo el de quien completa la solicitud. No muestra costo, precio, estado, asunto, fecha de emisión ni vigencia. El botón dice `Send request`.

Envía empresa, ambos correos, teléfono, ruta, servicio y carga a `POST /api/public-quotes/requests`. Esa ruta no exige sesión y usa el límite `PUBLIC_QUOTE_SUBMIT_LIMIT`. El esquema rechaza cualquier otro campo.

El servidor asigna la fecha, marca `client_submitted` y `customer_not_in_catalog`, guarda el correo de la empresa y el correo de quien solicita, y deja el estado `Quoted` sin costo, precio, BDM, número de servicio ni asunto. La respuesta solo trae el número. La página dice `We received your request` y `Our team will contact you about your quote.`

El aviso va solo al equipo, a los destinatarios configurados para ese servicio en Transport → Settings. No se envía al visitante. El asunto es `New quote request {número}`. El texto es plano e incluye contacto, ruta y carga. No dice que la cotización está lista, ni incluye precio, vigencia ni botón para aceptarla. Si no hay destinatarios, la solicitud se guarda y queda una advertencia sin datos personales.

Los correos internos de quien prepara una cotización viven en `web/src/features/quotes/model/preparer-emails.ts` y solo los carga el formulario de plataforma. No entran en el JavaScript de `/`, `/es` ni `/quotes`.

## Formulario interno

`/platform/brokerage/quotes` y la edición en la lista usan el mismo componente con la variante de plataforma. Siguen el catálogo de clientes, el BDM, el correo de quien prepara, el asunto, el costo, el precio y el estado. Crear y editar usan `POST /api/public-quotes` y `PUT /api/brokerage/freight-quotes/{número}`. Esas rutas exigen un usuario `company` con acceso a `brokerage`. `client_submitted` no forma parte de su esquema: siempre queda en falso y se mantienen las reglas de precio actuales. El correo interno no cambia: lo recibe quien preparó la cotización, más los destinatarios configurados.

## Archivos

| Capa | Archivo |
|------|---------|
| Ruta y metadatos | `web/src/app/quotes/page.tsx` |
| Formulario | `web/src/features/quotes/components/QuoteRequestForm.tsx` |
| Formulario de plataforma | `web/src/features/quotes/components/CabinaQuoteRequest.tsx` |
| Solicitud del cliente | `qct/modules/quotes/` y `web/src/features/quotes/api/client-quote-request.ts` |
| Encabezado de `/quotes` | `web/src/features/quotes/components/QuotePageHeader.tsx` |
| Correos internos | `web/src/features/quotes/model/preparer-emails.ts` |
| Router API | `api/app/routers/public_quotes.py` |

## Endpoints

| Método | Ruta | Quién |
|--------|------|--------|
| `GET` | `/api/public-quotes/locations/*` y `/ports` | Público |
| `GET` | `/api/public-quotes/customers` | Sesión |
| `GET` | `/api/public-quotes/bdms` | Sesión |
| `POST` | `/api/public-quotes` | Sesión. Crea la cotización interna |
| `POST` | `/api/public-quotes/requests` | Público. Solicitud del cliente |
| `PUT` | `/api/brokerage/freight-quotes/{número}` | Sesión. Edita una cotización |

Sin sesión, clientes, BDM y `POST /api/public-quotes` responden 401. Sin acceso, 403. Si la autenticación está apagada, 503. `tests/test_public_quotes_access.py` lo comprueba.

## Reinicio de la API

Al arrancar, la API vuelve a ejecutar los scripts de cotizaciones, entre ellos `scripts/100_public_freight_quotes_drayage_price_pending.sql` y `scripts/116_public_freight_quotes_client_submission.sql`.

El script 100 crea `client_submitted` si no existe y solo corrige cotizaciones internas de Drayage (`client_submitted IS NOT TRUE`). Su regla de precio es la misma que la del script 116. Por eso se pueden ejecutar varias veces sin rechazar ni cambiar una solicitud de cliente.

**Si ya hay una solicitud de Drayage, volver a una versión de la API que tenga el script 100 anterior puede causar el mismo error.** Antes de volver a esa versión, hay que corregir el script 100 también en esa versión. El `UPDATE` viejo pasaría la solicitud a `Working On The Price`, y ni la regla nueva ni la vieja aceptarían esa fila. La preparación de las tablas fallaría.

## Flujo del cliente

| Paso | Contenido | Para continuar |
|------|-----------|----------------|
| 1 · General details | Empresa, Company Email, Your Email y teléfono | Empresa y los dos correos válidos |
| 2 · Route and service | Pickup, delivery, equipo y servicio | Origen, destino, equipo y servicio |
| 3 · Cargo specifications | Commodity, peso, dimensiones, empaque y requisitos | Habilita `Send request` |

El formulario interno conserva costo, precio, estado y el botón `Submit quote` o `Save changes`.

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
