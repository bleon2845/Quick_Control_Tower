# Quotes (cotización pública de flete)

> **Cierre temporal:** los visitantes ya no ven el formulario. `/quotes` y la ventana de la landing muestran un aviso de contacto (`QuoteContactNotice.tsx`) hasta que exista un formulario solo para clientes. El equipo crea cotizaciones en `/platform/brokerage/quotes` con su sesión. Lo que sigue sobre el formulario público describe cómo funcionaba antes.

Formulario público en `/quotes`: cualquier visitante solicita una cotización de flete en tres pasos, sin cuenta. UI en **Next.js** y API en **FastAPI** (`/api/public-quotes/*`). La cotización queda vigente 72 horas.

## Archivos

| Capa | Archivo |
|------|---------|
| Ruta y metadatos | `web/src/app/quotes/page.tsx` |
| Formulario completo | `web/src/components/quotes/PublicQuotePage.tsx` |
| Países y prefijos telefónicos | `web/src/components/quotes/phoneCountries.ts` |
| Cliente HTTP | `web/src/lib/api.ts` (`apiListPublicQuoteStates`, `apiListPublicQuoteCities`, `apiListPublicQuoteZips`, `apiSubmitPublicQuote`) |
| Tipos | `web/src/types/public-quotes.ts` |
| Router API | `api/app/routers/public_quotes.py` |

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/public-quotes/locations/states` | Estados disponibles |
| `GET` | `/api/public-quotes/locations/cities` | Ciudades del estado elegido |
| `GET` | `/api/public-quotes/locations/zips` | Códigos postales de la ciudad elegida |
| `GET` | `/api/public-quotes/customers` | Busca clientes. **Requiere sesión** |
| `GET` | `/api/public-quotes/bdms` | Lista los BDM. **Requiere sesión** |
| `POST` | `/api/public-quotes` | Crea la cotización y devuelve número y vigencia. **Requiere sesión** |

Las consultas de ubicaciones y puertos son públicas. Las rutas que requieren sesión solo aceptan usuarios de tipo `company` con acceso a la página `brokerage`. Responden 401 sin sesión, 403 sin acceso y 503 si la autenticación está apagada. `tests/test_public_quotes_access.py` lo comprueba.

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

Mismo lenguaje visual que la [landing](Landing.md): encabezado oscuro compartido (`Header.tsx`) y contenido claro.

- **Tokens:** el contenedor raíz de `PublicQuotePage` lleva la clase `.qct-public` (tokens `ledger-*`, definidos en `globals.css`). No usar `data-theme="ledger"` aquí.
- **Superficies:** fondo papel con trama de puntos y un resplandor amarillo suave arriba; pasos en tarjetas blancas con borde `ledger-rule`.
- **Tipografía:** título del paso y de cada tarjeta en `font-serif`; etiquetas en mayúsculas pequeñas `ledger-ink-2`.
- **Campos:** `FIELD_CLASS` — fondo blanco, borde `ledger-rule`, foco con borde tinta y anillo amarillo.
- **Botones:** `PRIMARY_BUTTON_CLASS` (tinta, texto blanco) y `SECONDARY_BUTTON_CLASS` (blanco con borde). Ya no se usan `btn-primary` / `btn-secondary`, que están pensados para fondo oscuro.
- **Indicador de pasos (`StepNav`):** activo en amarillo, completado en tinta con check, pendiente con borde.
- **Asteriscos de obligatorio y errores:** `ledger-neg`.
- **Ruta decorativa (`RouteBackdrop`):** línea punteada dorada a la derecha del título, visible solo desde `lg`.

### Hover

| Elemento | Efecto |
|----------|--------|
| Opciones de equipo, commodity y empaque (`OptionButton`) | Se eleva ligeramente, borde y anillo amarillo, sombra |
| Chips de servicio (`ChipButton`) | Borde y anillo amarillo |
| Opción seleccionada | Fondo amarillo con borde tinta (sin hover) |
| Botones | Primario oscurece; secundario pasa el borde a tinta |
| Países en el selector de teléfono | Fondo `ledger-neutral-bg` |

## Pendientes conocidos

- Los textos del formulario están fijos en inglés dentro de `PublicQuotePage.tsx`; no pasan por `translations.ts`.
- El placeholder "Select a country first" se corta en anchos medios del campo de teléfono.
