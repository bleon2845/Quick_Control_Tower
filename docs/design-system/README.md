# Sistema de diseño Cabina

Cabina es el diseño aprobado para Quick Control Tower. Tiene dos variantes con los mismos componentes:

| Variante | Dónde se usa | Fondo | Barra superior |
|---|---|---|---|
| **Cabina clara** | Plataforma interna (`/platform/*`): tableros, tablas, formularios | Gris claro `#E9EBEE` con tarjetas blancas | Negra flotante `#0E1013` |
| **Grafito oscuro** | Página principal pública, acceso y cotización pública | Tinta `#0E1013` con retícula de puntos | Negra flotante translúcida |

En las dos variantes, el amarillo Quick `#FDD402` se reserva para la acción principal, el elemento activo y el dato que importa. No se usa como fondo de áreas grandes.

## Documentos

| Documento | Contenido |
|---|---|
| [01-fundamentos.md](01-fundamentos.md) | Colores, tipografía, espaciado, radios, sombras, íconos, movimiento, capas y puntos de quiebre |
| [02-navegacion.md](02-navegacion.md) | Barra superior, menú de módulo (panel blanco), sub-navegación, migas, indicador lateral y menú en celular |
| [03-componentes.md](03-componentes.md) | Botones, campos, controles, insignias, tarjetas KPI, tarjetas, tablas, gráficas, progreso, estados vacíos y modales |
| [04-plantillas-de-pagina.md](04-plantillas-de-pagina.md) | Estructura de tablero, lista, detalle, formulario por pasos y sección de la página pública |
| [05-contenido-y-accesibilidad.md](05-contenido-y-accesibilidad.md) | Títulos, idioma, formato de cifras y fechas, estados, accesibilidad y movimiento reducido |
| [tokens.css](tokens.css) | Variables CSS de las dos variantes, listas para importar |
| [PROMPT-NUEVO-MODULO.md](PROMPT-NUEVO-MODULO.md) | Prompt para crear un módulo nuevo siguiendo la arquitectura y este sistema de diseño |
| [PROMPT-MIGRACION-PLATAFORMA.md](PROMPT-MIGRACION-PLATAFORMA.md) | Fases y prompts para migrar las páginas de `/platform/*` a Cabina clara, página por página |

**Cambios recientes**
- Migración a Cabina clara terminada el 2026-11-27. La plataforma usa `data-theme="cabina"`. Grafito sigue en la página pública, el acceso y la cotización pública.
- 2026-11-26: al revisar Finanzas, el título de columna pasa a `#E6E8EB` (`--th-tx`) sobre `#1F232A`. El amarillo queda solo en la línea de 2 px. El orden de la página, las columnas, las etiquetas y los colores de serie de una pantalla existente se conservan. El detalle está en [PROMPT-MIGRACION-PLATAFORMA.md](PROMPT-MIGRACION-PLATAFORMA.md).
- 2026-11-24: el encabezado de tabla pasa a tinta + amarillo corporativo (`--th-*`). Se reemplaza el encabezado gris claro anterior.
- 2026-11-24: se aprueba la división en secciones con título (Titled Sections) para las páginas de módulo: `h2` de 17 px con marca amarilla, línea y enlace a la página de detalle.

## Láminas de componentes (estándar visual)

Estas láminas son la referencia obligatoria para construir componentes. Cada una indica sus medidas y reglas, y remite a la sección del documento correspondiente. Si el texto y la lámina no coinciden, se corrige el documento y se vuelve a generar la lámina.

| Lámina | Qué muestra | Documento |
|---|---|---|
| [01-kpi-cards.jpg](img/01-kpi-cards.jpg) | Anatomía de la tarjeta KPI: ícono, variación, valor, línea de tendencia, mes anterior y meta. Incluye variantes y estados de carga y sin datos | 03 §6 |
| [02-tablas-fijas.jpg](img/02-tablas-fijas.jpg) | Tabla fija: encabezados, identificadores, entidades, dinero, umbrales, estados, fila seleccionada, versión compacta y fila de totales | 03 §8 |
| [03-tabla-dinamica.jpg](img/03-tabla-dinamica.jpg) | Tabla dinámica: vistas con contador, búsqueda, filtros activos, columnas, densidad, exportación, acciones masivas, orden, selección, edición en línea y paginación | 03 §8 · 04 §3 |
| [04-tabla-estados.jpg](img/04-tabla-estados.jpg) | Fila expandida, selector de columnas, panel de filtros y estados de carga, vacío y error | 03 §8, §11 |
| [05-graficas-comparacion.jpg](img/05-graficas-comparacion.jpg) | Barras con meta, periodo actual frente al anterior, área frente al año anterior y gráfica combinada | 03 §9 |
| [06-graficas-composicion.jpg](img/06-graficas-composicion.jpg) | Barras apiladas, dona, ranking, mapa de calor, medidor, sparklines y tooltip | 03 §9 |
| [07-controles.jpg](img/07-controles.jpg) | Insignias de estado, botones, campos, control segmentado, pestañas, chips y tiles | 03 §1–5 |
| [08-secciones-modulo.jpg](img/08-secciones-modulo.jpg) | Página de módulo completa (Warehouse / Overview) dividida en secciones con título: marcas, líneas, columnas, separaciones y tamaños de título | 04 §1.1 |

## Referencias visuales aprobadas

Las imágenes están en `design-proposals/ct-cabina-2026-11/`:

| Imagen | Qué muestra |
|---|---|
| `A_Grafito_original_1_Centro_de_control.png` | Tablero con barra superior, tarjetas KPI, mapa, gráfica y agentes |
| `A_Grafito_Menu_opcion_1_Panel_blanco_Transporte.png` | **Menú de módulo aprobado:** panel blanco sobre la barra negra |
| `A_Grafito_original_3_Transporte_cotizaciones.png` | Lista con tabla, filtros, selección y panel de detalle |
| `A_Grafito_original_4_Almacen_inventario.png` | Tablero con mapa de calor, barras por cliente y línea de tiempo |
| `A_Grafito_original_5_Finanzas_tablero.png` | Tablero financiero con gráfica combinada, cartera y pasos de cierre |
| `web/img/views/*.jpg` | Vistas por módulo con el mismo sistema (Warehouse, Customer KPIs, Finance y Commercial) |
| `web/index.html` | Página pública Grafito oscuro, acceso y cotización |

## Cómo se usa en el código

- Los tokens viven en `tokens.css` y se exponen a Tailwind en `web/tailwind.config.js` (ver la sección 9 de [01-fundamentos.md](01-fundamentos.md)).
- Los componentes sin lógica de negocio van en `web/src/shared/ui/`. Los de un módulo, en `web/src/features/<modulo>/components/`, como indica `docs/architecture/target-architecture.md`.
- Migración a Cabina clara terminada el 2026-11-27. `/platform/*` usa `data-theme="cabina"`. `web/src/components/` ya no existe. Las clases `ledger-*` que quedan están en el formulario de cotización; la piel de plataforma las reasigna a tokens de Cabina. Grafito no cambia.
