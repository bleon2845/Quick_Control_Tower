# 03. Componentes

Los valores corresponden a Cabina clara. Cuando el componente cambia en Grafito oscuro, se indica en la columna o nota correspondiente. Los componentes sin lógica de negocio van en `web/src/shared/ui/`.

## 1. Botones

Lámina de referencia para las secciones 1 a 5: [07-controles.jpg](img/07-controles.jpg).

| Variante | Estilo (Cabina clara) | Grafito oscuro | Uso |
|---|---|---|---|
| **Primary** | Fondo `#FDD402`, texto `#0B0C0E` 600, sombra `--sh-primary` | Igual | Una acción principal por vista: "New Quote", "Run Pre-invoice", "Continue" |
| **Secondary** | Fondo `--s1`, borde `--b2`, texto `--t1` 500 | Fondo transparente, borde `--inkline2`, texto `--d1` | Acciones de apoyo: "Export", "Back", "Clear" |
| **Ghost** | Sin fondo, texto `--t2` | Texto `--d2` | Acciones terciarias en barras de herramientas |
| **Ink** | Fondo `#0B0C0E`, texto blanco | Fondo `#EDEEF0`, texto `#0B0C0E` | Acción fuerte sobre fondo amarillo (por ejemplo, en el panel "Your Request") |
| **Danger** | Fondo rojo al 12%, texto `--neg` | Igual | Eliminar, anular |
| **Icon** | Cuadrado de 32 × 32 px con la variante que corresponda | Igual | Acciones de una sola acción con tooltip |

Tamaños: normal 32 px de alto, relleno `0 12px`, radio 8, texto 13 px; grande (`lg`) 40–44 px, relleno `0 16–20px`, radio 10, texto 14–15 px. Separación ícono-texto 7 px. Ícono de 15 px.

Estados: hover aclara el fondo (`#FFDE2E` en primary) · presionado `translateY(1px)` · deshabilitado con fondo `--s3` (oscuro: `--ink3`) y texto `--t3`, sin sombra · cargando con el QLoader sm (18 px, solo pista y arco) y texto en gerundio ("Saving…"). Mientras carga, el botón conserva los colores de su variante, bloquea el clic y lleva `aria-busy`.

## 2. Campos de formulario

| Elemento | Cabina clara | Grafito oscuro |
|---|---|---|
| Campo de texto | Alto 32 px (formularios largos: 40–44 px), relleno `0 10–12px`, radio 8–10, borde `--b2`, fondo `--s1` | Alto 40 px, fondo `#0E1013`, borde `--inkline2`, texto `--d1` |
| Foco | Borde `--t1` y halo amarillo `0 0 0 3px rgba(253,212,2,.4)` | Borde amarillo y halo `rgba(253,212,2,.18)` |
| Error | Borde `#DC2626` y halo rojo al 12%, mensaje 13 px `#B91C1C` bajo el campo | Igual |
| Solo lectura | Fondo `--s2`, texto `--t2` | Fondo `--ink2`, texto `--d2` |
| Etiqueta | 12.5–13.5 px, 600, `--t2`, asterisco rojo si es obligatorio | `--d2` |
| Ayuda | 12–12.5 px, `--t3`, debajo del campo | `--d3` |
| Buscador con resultados | Lista blanca bajo el campo, radio 10, sombra de menú, filas de 8 × 12 px con hover `#FFF8D6` | Igual (la lista siempre es clara) |

Otros controles:
- **Casilla:** 15–18 px, radio 4–5, borde `--b2`; marcada, fondo amarillo y check `#0B0C0E`.
- **Teléfono:** selector de prefijo de 130 px más el número.
- **Área de texto:** alto de 64–76 px, redimensionable solo en vertical.

## 3. Controles de selección

| Control | Estilo | Uso |
|---|---|---|
| **Segmentado** | Contenedor `--s3` con borde `--b1`, radio 9, relleno 3 px; opciones de 26 px de alto, 12.5 px, 500. La activa lleva fondo `--s1`, texto `--t1` y sombra leve | Periodo (Today / Month / Year), vista (por cliente / realista) |
| **Tabs** | Texto 13 px, 500, `--t2`, separación 22 px, alto 38 px; la activa en `--t1` con subrayado amarillo de 2 px | Pestañas dentro de una tarjeta |
| **Chip** | Pastilla de 36–38 px, radio completo, borde `--b2`, ícono de 16 px; seleccionado con fondo amarillo y borde `--t1` | Opción única corta: tipo de servicio, sí/no, tipo de tarifa |
| **Tile** | Tarjeta de 66–92 px de alto, radio 12, ícono de 20–22 px sobre el texto de 12–12.5 px 600; hover con borde amarillo y elevación de 1–2 px; seleccionado con fondo amarillo | Opción con ícono: equipo, mercancía, empaque |

## 4. Insignias de estado

Alto 22 px (20 px dentro de KPI), relleno `0 8px`, radio 6, texto 12 px 500, punto de 6 px del color del texto. Fondo del mismo color al 9–12% y borde al 22–24%.

| Variante | Color | Estados típicos |
|---|---|---|
| `pos` | `--pos` | Won, Received, Reviewed, On Target, Done, Ahead |
| `neg` | `--neg` | Lost, Urgent, P1, Overdue, Below Target |
| `warn` | `--warn` | Pending, Price Review, Waiting POD, Difference, P2 |
| `info` | `--info` | Sent, Proposal, In Progress |
| `y` (amarilla) | Texto `--y-ink`, fondo `--y-soft` | AI Draft, Receiving, In Review, porcentaje destacado |
| `n` (neutra) | Texto `--t2`, fondo `--s3` | New, Draft, Scheduled |

Otros indicadores:
- **Contador:** mono 11 px, relleno `1px 6px`, radio 5, fondo `--s3`.
- **Punto en vivo:** 7 px verde con halo de 3 px al 22%. Acompaña "Data as of…" y "Synced with the CRM".

## 5. Avatares

- **Persona:** círculo de 24 px (30 px en la barra), iniciales de 10 px 600, fondo `--s3`, borde `--b2`. El usuario actual va en amarillo.
- **Cliente u organización:** cuadrado de 24 px con radio 6 e iniciales del nombre.
- **Foto de líder:** círculo de 38–84 px con anillo de 1.5 px `--inkline2` (amarillo al pasar el mouse). La foto tiene fondo amarillo de marca.

## 6. Tarjeta KPI

Lámina de referencia: [01-kpi-cards.jpg](img/01-kpi-cards.jpg).

| Parte | Estilo |
|---|---|
| Contenedor | Tarjeta (`--s1`, borde `--b1`, radio 12, sombra `--sh`), relleno `14px 16px 12px` |
| Fila superior | Caja de ícono de 28 px (radio 8, fondo `--s3`; amarilla en la destacada) + etiqueta 12.5 px 500 `--t2`; a la derecha la variación en insignia `pos` o `neg` de 20 px |
| Cifra | 28 px, 600, −0.03em, cifras tabulares |
| Tendencia | Sparkline de 96 × 28 px a la derecha de la cifra: línea de 1.6 px con relleno degradado al 25%. Color `--slate`; amarillo en la destacada |
| Nota | 11.5 px `--t3`: meta, comparación o contexto ("Target 95%", "vs October") |
| Destacada | Solo la primera de la fila: borde amarillo al 55% y degradado amarillo al 9% en la parte superior |

Las tarjetas KPI van en fila de 4 con separación de 12 px. La variación negativa usa el signo menos tipográfico (`−`), no el guion.

## 7. Tarjeta

- **Contenedor:** `--s1`, borde `--b1`, radio 12, sombra `--sh`.
- **Encabezado:** 48 px de alto, relleno `0 16px` y borde inferior `--b1`. El título (`h3`) va en 13.5 px 600 con ícono opcional de 15 px; a la derecha, una acción ("View all ›"), una leyenda o una insignia.
- **Cuerpo:** relleno de 16 px. Las tablas y gráficas van sin relleno lateral cuando ocupan el ancho.
- **Avisos dentro de la tarjeta:** caja `--s2` con borde `--b1` y radio 10, ícono de estado, texto de 12.5 px y una acción "View ›".
- **Nota del agente:** fondo `--y-soft`, borde amarillo al 45% y radio 10; título con ícono `sparkles` y hora a la derecha.

## 8. Tablas

Láminas de referencia: [02-tablas-fijas.jpg](img/02-tablas-fijas.jpg), [03-tabla-dinamica.jpg](img/03-tabla-dinamica.jpg) y [04-tabla-estados.jpg](img/04-tabla-estados.jpg).

| Elemento | Estilo |
|---|---|
| Encabezado (tinta + línea amarilla) | Alto 36 px, relleno `0 12px`, fondo tinta `--th-bg` (#1F232A), título de columna 12 px 600 en `--th-tx` (#E6E8EB) y solo el borde inferior en `#FDD402` (`--th-accent`), de 2 px. El título no va en amarillo y no se parte en dos líneas. Se usa igual en tablas fijas y dinámicas, también en el estado de carga |
| Orden en encabezado | Ícono de orden inactivo en `--th-icon` (#8D9199). La columna ordenada muestra la flecha en `--th-accent`. Una sola columna ordenada a la vez |
| Casilla en encabezado | Fondo transparente con borde #6E737C; parcial o completa en amarillo |
| Fila | Alto 44 px (36 px en densidad compacta), relleno `0 12px`, texto 13 px, borde inferior `--b1`; la última sin borde |
| Cifras y dinero | Alineados a la derecha, cifras tabulares; montos en 600 |
| Identificadores | Mono 12 px (QCT-26-00412, SO-48211, AA-02-B2) |
| Cliente | Avatar cuadrado + nombre en 500 |
| Ruta | "Origen → Destino" con la flecha en `--t3` |
| Margen | Color por umbral: verde si cumple la meta, ámbar si está a menos de 3 pp, rojo si no |
| Estado | Insignia de la sección 4 |
| Progreso en celda | Barra de 5–6 px con el color del estado |
| Fila al pasar el mouse | Fondo `--s2` |
| Fila seleccionada | Fondo amarillo al 12% y barra amarilla de 2 px en el borde izquierdo |
| Selección múltiple | Columna de casillas de 40 px |
| Acciones de fila | Ícono `more` de 16 px en `--t3` en la última columna |
| Pie | Conteo ("1–9 of 2,318") y paginación con botones secundarios |

Reglas:
- No partir texto en celdas ni en títulos de columna: `white-space: nowrap`. Si el encabezado no cabe, la tabla se desplaza en horizontal.
- Las columnas salen en el orden de la API. No se reordenan alfabéticamente.
- No se agrega una barra de título y conteo si la pantalla anterior no la tenía, ni se quita un título que ya estaba encima de la tabla.
- Umbral en celda: verde `#E6F0E8` / `#1F6F4A`, ámbar `#FBF3D0` / `#8A6400`, rojo `#F6E3DF` / `#A8332B`. La fila TOTAL queda neutra.
- Las tablas largas usan paginación o desplazamiento interno; nunca empujan la página.

## 9. Gráficas

Láminas de referencia: [05-graficas-comparacion.jpg](img/05-graficas-comparacion.jpg) y [06-graficas-composicion.jpg](img/06-graficas-composicion.jpg).

| Regla | Detalle |
|---|---|
| Serie principal o periodo actual | Amarillo `#FDD402` (en áreas, línea `#E0B800` de 2.2 px y relleno degradado al 35%) |
| Serie de comparación | `#3A3F47` en barras; `#0E1013` punteada (5 4) en líneas |
| Meta | Línea roja punteada `#D23B3B` de 1.4 px con su etiqueta a la derecha ("Target 95%") |
| Línea sobre barras | `#0E1013` de 1.6 px con puntos blancos de borde oscuro; el último punto es más grande |
| Último periodo | Etiqueta del eje en `--t1` 600; resto en `--t3` 400 |
| Rejilla | Solo horizontal, 4 líneas en `--b1`; valores del eje a la izquierda en 10.5 px `--t3` |
| Barras | Radio de 3 px arriba; en barras agrupadas, 3 px entre la serie A y la B |
| Leyenda | En el encabezado de la tarjeta: cuadro de 10 px (o línea de 12 × 2 px) + texto 11.5 px `--t3`. El color del cuadro es el de su serie |
| Página que ya existe | Se conservan series, colores y posición de etiquetas. No se pinta un nombre de eje sobre el gráfico ni se agrega un subtítulo explicativo. La línea de cumplimiento es `#FDD402` solo en el trazo; montos y porcentajes no van en amarillo. Barras agrupadas: un pastel distinto por serie y el valor sobre cada barra. La leyenda del mapa de calor no tapa el gráfico |
| Escala | Si los valores se concentran cerca del máximo (por ejemplo 90–99%), el eje empieza en un mínimo útil (80%) para que las diferencias se vean |
| Dona | Trazo de 16 px, separación de 2 px entre segmentos y valor al centro en 24 px 600 |
| Mapa de calor | Celdas de 15 px, radio 3; escala libre → baja → media → alta → llena (`--s3`, amarillo al 18%, al 45%, `#FDD402`, `#0E1013`) |

## 10. Barras de progreso y pasos

- **Barra:** 6 px de alto (4 px en tarjetas pequeñas), radio 9, pista `--s3` y relleno amarillo, o del color del estado.
- **Pasos de un proceso** (por ejemplo, el cierre de facturación): círculos de 24 px unidos por líneas de 2 px.
  - Completado: verde con check blanco.
  - Actual: amarillo con halo `0 0 0 4px var(--y-soft)`.
  - Pendiente: `--s3` con número.
- **Indicador de pasos de un formulario:** círculos de 28 px con número.
  - Activo: amarillo.
  - Completado: tinta con check.
  - Pendiente: solo borde.

## 11. Estados vacío, carga y error

Todo componente con datos contempla los tres estados. Las páginas nuevas usan estas reglas de carga. Los esqueletos que ya existen en otros módulos siguen vigentes hasta su migración.

### Carga

1. Primera carga de una página: `PageLoader` en el área de contenido. La barra superior y el menú siguen visibles y se pueden usar.
2. Recarga (cambio de fecha, sitio, filtro o refresco automático): la vista anterior se queda en pantalla, atenuada al 60% si los datos cambian de contexto, y `RefreshBar` arriba del contenido. Nunca se vacía la pantalla.
3. Sección que carga sola (tarjeta, grilla, gráfico, panel): `QLoader` md dentro de la sección. El resto de la página ya se puede usar.
4. Botón que guarda o envía: `Button` busy (`QLoader` sm), con texto en gerundio. Evita el doble envío.
5. Tiempos: `useDelayedLoading`. No se muestra nada si los datos llegan en menos de 300 ms; si aparece, se queda mínimo 500 ms.
6. Accesibilidad: `role="status"`, texto visible "Loading {module}…" y movimiento reducido = Q estática.

### Loader Q Eléctrica

| Tamaño | Medida | Qué se ve |
|---|---|---|
| lg | 120 px | Página. Debajo, texto mono de 13 px `--t1`: "Loading {module}…" / "Cargando {module}…", con un cursor de bloque de 7×14 px que parpadea cada 1 s. Segunda línea opcional de 12 px `--t3`. |
| md | 56 px | Sección. El mismo dibujo, con texto mono opcional de 11.5 px `--t2`. |
| sm | 18 px | Botón o en línea. Solo pista y arco, sin rayo. Pista en `currentColor` al 25% y arco en `currentColor`, para que funcione sobre el botón amarillo y sobre los demás. |

Anatomía, en un SVG de `viewBox` 0 0 120 120:

- Pista: círculo en 60, 60, radio 46, sin relleno, trazo `--b1`, grosor 12.
- Arco: el mismo círculo, trazo `--y`, grosor 12, extremo redondeado y trazo `72 217`. Gira 360° cada 1.6 s con `cubic-bezier(.6,.1,.4,.9)`. El origen de la rotación es el centro.
- Rayo: relleno `--t1`. El trazo usa el color de la superficie (por defecto `--s1`), grosor 6, para cortar el anillo como en el logo. Destella en `--y` una vez por vuelta, con la misma duración de 1.6 s.
- Con `prefers-reduced-motion: reduce` no hay giro, destello ni parpadeo. Se ve la Q estática (pista, arco fijo y rayo) con el texto.
- El contenedor lleva `role="status"` y `aria-live="polite"`. El SVG lleva `aria-hidden="true"`. El texto visible es el nombre accesible. En sm, el botón lleva `aria-busy="true"`.
- La línea de recarga mide 2 px, con fondo `--s3` y un segmento `--y` del 25% que se desliza en 1.4 s. Si no está activa, no ocupa espacio. Con movimiento reducido, la barra queda completa en `--y` y estática.

| Estado | Diseño |
|---|---|
| Vacío | Ícono de 20 px en caja `--s3`, una frase que explica qué falta y una acción para resolverlo ("No receipts today. Schedule an ASN") |
| Error | Caja con borde rojo, fondo rojo al 6% y texto `--neg`: qué falló y qué hacer ("We couldn't load billing. Try again"), con botón secundario "Try Again" |

## 12. Modales y paneles

- **Modal:** fondo `--s1`, radio 16–18, sombra `--sh-pop` y relleno `28–36px`. La capa del fondo va en `rgba(14,16,19,.35)`. Título en Title Case de 20–26 px 600. Botón principal a la derecha y secundario a la izquierda.
- **Panel lateral de detalle:** a la derecha de la tabla, del alto de la tarjeta, con el encabezado del registro, datos en pares etiqueta/valor (12 px `--t3` y 13 px), nota del agente, historial y acciones fijas al pie.
- **Acceso:** pantalla dividida.
  - Izquierda: Grafito oscuro con el logo formándose con puntos.
  - Derecha: fondo `#E9EBEE` con tarjeta blanca de 440 px.
  - Flujo en 3 pasos: correo y contraseña, código de 6 dígitos y confirmación.
  - Las cajas del código miden 56 px, con avance automático y pegado del código completo.

## 13. Atajos de teclado

Etiqueta `kbd`: mono 10.5 px, borde `--b2`, radio 5, relleno `1px 5px`, fondo `--s2`. Se usa en el buscador (`Ctrl K`) y en el pie del menú de módulo (`G` + letra).
