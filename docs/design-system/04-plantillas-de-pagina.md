# 04. Plantillas de página

Todas las páginas de la plataforma comparten el mismo esqueleto y cambian solo el cuerpo.

## 1. Esqueleto común (plataforma)

```text
┌──────────────────────────── barra superior flotante (52 px) ────────────────────────────┐
└──────────────────────────────────────────────────────────────────────────────────────────┘
  [■ Module] │ [Tab][Tab activa][Tab]                               ● Data as of 10:00 AM
  Page Title                                              [Today|Month|Year] [Export] [+ Primary]
  subtítulo de una línea
  ┌ KPI ┐ ┌ KPI ┐ ┌ KPI ┐ ┌ KPI ┐
  ┌──────────── cuerpo según la plantilla ────────────┐
```

| Zona | Regla |
|---|---|
| Relleno de página | `80px 24px 20px` (la barra flota sobre los 80 px superiores) |
| Sub-navegación | Margen inferior de 14–16 px (ver [02-navegacion.md](02-navegacion.md#3-sub-navegación-del-módulo)) |
| Encabezado | `h1` de 22 px 600 en Title Case, subtítulo de 13 px `--t2` y acciones a la derecha: control de periodo, botón secundario y como máximo un botón principal |
| KPI | Fila de 4 tarjetas, separación de 12 px, margen inferior de 12 px; la primera es la destacada |
| Cuerpo | Secciones con título (ver 1.1). Con una sola fila de secciones, la página cabe en una pantalla y las tarjetas desplazan su contenido por dentro. Con dos o más filas, la página se desplaza en vertical y la barra superior queda fija |

### 1.1 Secciones del módulo (Titled Sections, aprobado)

Lámina: [08-secciones-modulo.jpg](img/08-secciones-modulo.jpg) (Warehouse / Overview).

Una **sección** agrupa una o más tarjetas bajo un título de sección (`h2`) que va **fuera** de las tarjetas. Cada página de módulo divide su cuerpo en secciones; por ejemplo, Order Flow y Orders by Priority en Warehouse / Overview. Si la página ya existe, se conservan sus secciones, su orden y la cantidad de tarjetas por fila. Esta plantilla no las reemplaza.

```text
▌Order Flow  186 ───────────────── Open Status Out ›    ▌Orders by Priority  ● 12 urgent ── Open List ›
┌ Status Distribution ─────────────── 186 orders ┐       ┌ Waiting Orders ───────── Oldest first ┐
│                                                 │       │ ▓▓ encabezado tinta + línea amarilla ▓│
└─────────────────────────────────────────────────┘       │ filas                                 │
┌ Orders In and Lines Picked by Hour ── leyenda ─┐       │                                       │
└─────────────────────────────────────────────────┘       └───────────────────────────────────────┘
                              (26 px entre filas de secciones)
▌Inbound and Docks  26 ASN ─────── Open Status In ›     ▌Inventory Health ─────── Open Replenishment ›
┌ Dock Schedule Today ──────────────── leyenda ──┐       ┌ Pick-Face Levels ──────── Aisles A–E ┐
```

| Elemento | Regla |
|---|---|
| Título de sección (`h2`) | 17 px, 600, −0.015em, `--t1`, Title Case. Alto de la línea de título 30 px y margen inferior de 10 px |
| Marca | Barra amarilla `--y` de 4 × 18 px, radio 2, a la izquierda del título |
| Contador o insignia | Opcional, después del título: contador mono (`.cnt`, por ejemplo "186" o "26 ASN") o insignia de estado ("12 urgent") |
| Línea | 1 px `--b2` que ocupa el espacio libre entre el título y el enlace |
| Enlace | Opcional, a la derecha: 12.5 px `--t2` con chevron, lleva a la página de detalle ("Open Status Out ›"). El texto dice a dónde va |
| Tarjetas de la sección | Debajo del título, separadas 12 px entre sí. Su título (`h3`) es 13.5 px 600 en Title Case y nombra el contenido, no repite la sección ("Status Distribution", "Waiting Orders") |
| Columnas | Columna principal `1fr` + lateral de 520 px (440–520 según la plantilla), 16 px entre columnas. Cada columna tiene su propio título de sección |
| Filas | 26 px entre filas de secciones. Las secciones de una misma fila alinean su título arriba; la tarjeta más baja estira su alto para igualar la fila |
| Orden de lectura | De izquierda a derecha y de arriba abajo: primero el flujo o la vista general (principal), luego lo que requiere acción (lateral). La sección más importante va arriba a la izquierda |
| Cantidad | De 2 a 6 secciones por página. Si una sección necesita más de 3 tarjetas, debe ser una página propia del módulo |
| Sin sección | Una página de lista con una sola tabla (plantilla 3) no lleva título de sección: el `h1` cumple esa función |

**No usar:** títulos de sección dentro de las tarjetas, separadores con sombra, títulos de sección en mayúsculas sostenidas, ni más de un enlace por título.

## 2. Tablero

Referencias: `A_Grafito_original_1_Centro_de_control.png`, `A_Grafito_original_5_Finanzas_tablero.png` y `web/img/views/fin_budget.jpg`.

```text
┌ KPI ┐ ┌ KPI ┐ ┌ KPI ┐ ┌ KPI ┐
┌──────── gráfica principal (1fr) ────────┐ ┌─ lateral (470–520 px) ─┐
│                                          │ │ tabla corta / dona     │
├──────── tabla o segunda gráfica ────────┤ ├─ aviso / agente       ─┤
└──────────────────────────────────────────┘ └────────────────────────┘
```

- Columna principal flexible y lateral fija de 440–520 px.
- La gráfica principal muestra la serie actual en amarillo y la comparación en tinta.
- El lateral resume: desglose por cliente o línea, dona de participación, aviso con acción y nota del agente.

## 3. Lista con detalle

Referencia: `A_Grafito_original_3_Transporte_cotizaciones.png`.

```text
[Todas 2,318] [Requieren acción 142] [Borradores IA 6] ...        (tabs con contador)
[Buscar…] [Nov 2026 ▾] [Servicio ▾] [+ Más filtros]   2 seleccionadas · Asignar · Exportar
┌────────────────── tabla (1fr) ──────────────────┐ ┌─ detalle (320–360 px) ─┐
│ ☐ │ ID │ Cliente │ Ruta │ Servicio │ Venta │ …  │ │ encabezado del registro │
│   fila seleccionada con borde amarillo           │ │ pares etiqueta / valor  │
│ 1–9 of 2,318                    [Prev] [Next]    │ │ nota del agente         │
└──────────────────────────────────────────────────┘ │ historial · acciones    │
                                                     └─────────────────────────┘
```

- Filtros en una sola fila: buscador, fecha, filtros principales y "More filters". Las acciones masivas aparecen solo con selección.
- La fila seleccionada abre el panel de detalle a la derecha, sin cambiar de página.

## 4. Operación en vivo

Referencias: `A_Grafito_original_4_Almacen_inventario.png`, `web/img/views/wh_out.jpg` y `web/img/views/wh_rep.jpg`.

- **Distribución de estados:** barra apilada de 14 px y, debajo, tarjetas pequeñas por estado (punto de color, nombre, cifra de 22 px y variación).
- **Mapa de calor:** ocupación o niveles, con leyenda y tooltip oscuro (`#0E1013`, texto blanco 12 px) sobre la celda señalada.
- **Línea de tiempo de muelles:** carriles de 22 px, bloques amarillos (recibo) y tinta (despacho), y línea roja "Now".

## 5. Formulario por pasos

Referencia: cotización en `design-proposals/ct-cabina-2026-11/web/index.html` (vista `#qview`).

```text
┌─ izquierda (340 px) ─┐  ┌──────────── formulario (1fr) ────────────┐
│ Título               │  │ Step Title                                │
│ subtítulo            │  │ subtítulo                                 │
│ ① General Details    │  │ [campo]            [campo]                │
│ ② Route and Service  │  │ [campo]            [campo]                │
│ ③ Cargo Specs        │  │ [tile][tile][tile][tile][tile]            │
│ ┌ Your Request ────┐ │  │ ───────────────────────────────────────── │
│ │ resumen amarillo │ │  │ [Back] [Clear]                [Continue ›]│
│ └──────────────────┘ │  └───────────────────────────────────────────┘
└──────────────────────┘
```

- Campos en dos columnas para que cada paso quepa en una pantalla.
- Las opciones con ícono van como tiles y las opciones cortas como chips.
- El panel de resumen es amarillo con texto tinta y repite origen, destino y datos clave; cuando el formulario está completo, incluye el botón de enviar.
- "Continue" queda deshabilitado hasta completar el paso. Los errores aparecen bajo el campo y en un aviso al pie.
- La confirmación muestra un check en círculo amarillo, el número (por ejemplo, QCT-26-00417) con "Copy Number", la vigencia y el resumen en pares etiqueta/valor.

## 6. Sección de la página pública (Grafito oscuro)

Referencia: `design-proposals/ct-cabina-2026-11/web/index.html`.

```text
┌─ izquierda (~400 px) ─────┐  ┌──────── visual (1fr) ────────┐
│ TÍTULO CON PUNTOS         │  │ ventana de navegador con     │
│ Section Title             │  │ la vista, mapa, consola o    │
│ texto de apoyo            │  │ diagrama                      │
│ ▸ Vista 1 (activa)        │  │                              │
│   Vista 2                 │  │                              │
│ [líder de la sección]     │  └──────────────────────────────┘
└───────────────────────────┘
```

- Cada sección mide una pantalla en escritorio y se navega con un gesto (ver la sección 3 del mapa de componentes de `HANDOFF_CURSOR.md`).
- El título de cada sección lo forman los mismos puntos de la animación del logo.
- La ventana de navegador lleva una barra gris de 40 px, tres puntos, la URL con "…" si no cabe y la etiqueta "Example data". Contiene una imagen 16:10 o 16:9.
- Las vistas rotan cada 6 s solo mientras la sección se ve; un clic fija una vista.
- El líder de la sección aparece en una tarjeta pequeña con foto, nombre y rol.
