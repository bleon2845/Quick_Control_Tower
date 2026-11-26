# Migración de la plataforma interna a Cabina clara

Prompts para llevar todas las páginas de `/platform/*` al sistema de diseño Cabina clara, una fase a la vez, para revisar los cambios página por página.

## Cómo se usa

1. Ejecuta primero la **fase 0** (base). Sin ella, las demás fases no tienen componentes ni navegación nuevos.
2. Para cada fase de la tabla, usa el **prompt de fase**. Llena los campos entre corchetes con los datos de la tabla.
3. Cada fase se detiene dos veces: primero con el plan de diseño y después con las capturas de antes y después. No pases a la siguiente sin aprobar la anterior.
4. Al final, ejecuta el **prompt de cierre**.

Antes de empezar, haz commit del trabajo en curso de Warehouse Receiving (`web/src/features/warehouse/`, `web/src/app/platform/warehouse/receiving/` y sus pruebas y SQL). Así la migración no se mezcla con esos cambios.

## Fases

| Fase | Módulo | Páginas (rutas) | Referencia visual |
|---|---|---|---|
| 0 | Base | Tokens, navegación, encabezado de página, componentes de `web/src/shared/ui/` y tema de gráficas | Láminas 01–08 |
| 1 | Warehouse | `/platform/operational-overview` (Warehouse Overview, piloto) | Lámina 08 |
| 2 | Warehouse | `/platform/warehouse/receiving`, `/receiving/dashboard`, `/receiving/receipts` | `wh_in.jpg`, láminas 02–04 |
| 3 | Warehouse | `/platform/warehouse/storage` (recorrido 3D) | `wh3d_*.jpg`, `A_Grafito_original_4_Almacen_inventario.png` |
| 4 | Customer KPIs | `/platform/customer-kpi/inbound`, `/outbound`, `/settings` | `kpi_*.jpg` |
| 5 | Finance | `/platform/finances`, `/finances/dashboard` | `A_Grafito_original_5_Finanzas_tablero.png`, `fin_*.jpg` |
| 6 | Finance | `/platform/finances/billing`, `/finances/settings`, `/settings/customers`, `/settings/status-automations` | `fin_billing.jpg`, láminas 02–04 |
| 7 | Commercial | `/platform/commercial`, `/commercial/dashboard` | `com_*.jpg` |
| 8 | Transportation (Brokerage) | `/platform/brokerage`, `/brokerage/dashboard`, `/brokerage/quotes`, `/brokerage/quote-list` | `A_Grafito_original_3_Transporte_cotizaciones.png` |
| 9 | Transportation (Brokerage) | `/platform/brokerage/settings`, `/platform/rates` | Láminas 03, 04 y 07 |
| 10 | Inicio y Settings | `/platform`, `/platform/settings/users`, `/settings/automations`, `/settings/etl-status` | `A_Grafito_original_1_Centro_de_control.png` |
| 11 | Cierre | Retiro del tema Ledger, del menú lateral y de los componentes viejos | — |

Las imágenes `*.jpg` sin ruta están en `design-proposals/ct-cabina-2026-11/web/img/views/`. Las `A_Grafito_*` están en `design-proposals/ct-cabina-2026-11/`. Las láminas están en `docs/design-system/img/`. Si una referencia y una lámina no coinciden, manda la lámina.

## Prompt de la fase 0 (base)

```text
No ejecutes git commit, git stash, git clean, git reset, git checkout, git switch ni git restore.

Módulo: plataforma interna (frontend, web/)
Objetivo: fase 0 de docs/design-system/PROMPT-MIGRACION-PLATAFORMA.md: dejar lista la base de Cabina clara para migrar las páginas de /platform/* una por una. En esta fase no se rediseña ninguna página.

Alcance:
1. Tokens: lleva docs/design-system/tokens.css (variante Cabina clara, incluidos --th-*) a web/tailwind.config.js y a globals.css según 01-fundamentos.md §9. Fuentes IBM Plex Sans y Mono con next/font. El tema Ledger sigue funcionando para las páginas que no se han migrado.
2. Navegación (02-navegacion.md):
   - barra superior negra flotante;
   - menú de módulo en panel blanco;
   - sub-navegación del módulo;
   - indicador del usuario y menú en celular.
   Reemplaza el menú lateral (web/src/components/platform/AppSidebar.tsx y AppShell.tsx) y conserva:
   - las mismas rutas y permisos de PlatformFeatureGuard;
   - las claves de i18n;
   - ApiOfflineBanner;
   - el cierre de sesión.
   Las páginas que aún no se han migrado deben verse completas y usables dentro de la navegación nueva. Si alguna se rompe, dilo en el plan.
3. Encabezado de página: un componente con h1 de 22 px en Title Case, subtítulo, "Data as of" y acciones a la derecha (control de periodo, botón secundario y como máximo un botón principal amarillo). Reemplaza a ModulePageHeader.tsx sin borrarlo todavía.
4. Componentes en web/src/shared/ui/. Completa o corrige los que ya existen (kpi-card, fixed-table, dynamic-table, panel-card, section-title, state-message, status-badge) según 03-componentes.md y las láminas 01–08:
   - tarjeta KPI con sus variantes y estados;
   - tabla fija y tabla dinámica con encabezado tinta + amarillo, vistas, búsqueda, filtros como chips, columnas, densidad, exportar, acciones masivas, orden, selección y paginación;
   - insignia de estado;
   - título de sección (Titled Sections, 04 §1.1);
   - tarjeta;
   - estados de carga, vacío y error;
   - botones, campos, control segmentado, pestañas y chips;
   - modal y panel lateral de detalle.
   Ningún componente lleva lógica de negocio.
5. Gráficas: un tema de ECharts con los colores de 03 §9 (amarillo actual, #3A3F47 comparación, #5F6B85 tendencia, rojo punteado para la meta, solo líneas guía horizontales y tooltip oscuro), y un contenedor de gráfica con leyenda en el encabezado y los tres estados.
6. Página de referencia solo para desarrollo (por ejemplo /platform/dev/design-system), que muestre todos los componentes como en las láminas. Si NODE_ENV es production, debe devolver 404.

Antes de escribir código:
1. Lee:
   - AGENTS.md;
   - docs/architecture/target-architecture.md (sección 10);
   - todo docs/design-system/: README.md, tokens.css y 01 a 05;
   - web/src/components/platform/*;
   - web/src/app/platform/layout.tsx;
   - web/src/shared/ui/*;
   - web/tailwind.config.js.
2. Mira las láminas docs/design-system/img/01 a 08 y design-proposals/ct-cabina-2026-11/A_Grafito_Menu_opcion_1_Panel_blanco_Transporte.png.
3. Responde con:
   - archivos a crear o cambiar;
   - cómo conviven Ledger y Cabina mientras dura la migración;
   - qué componentes de shared/ui corriges y cuáles creas;
   - cómo se arma el menú de módulos a partir de las rutas actuales del menú lateral;
   - pruebas y riesgos.
4. Espera mi aprobación.

Reglas:
- Usa solo los tokens (vía Tailwind). Nada de colores, tamaños ni sombras sueltos.
- Sin librerías nuevas. Íconos de lucide-react. ECharts ya está instalado.
- Todos los textos en web/src/i18n/translations.ts (EN predeterminado y ES), títulos en Title Case.
- Accesibilidad:
  - foco visible amarillo;
  - uso completo con teclado (el menú de módulos se abre con teclado y Escape lo cierra);
  - aria-label en botones de solo ícono;
  - contraste 4.5:1.
- No cambies la API, los endpoints, la autenticación, AGENTS.md, la arquitectura ni tests/architecture.
- La API local lee la base de producción. Durante la revisión no pulses guardar, aprobar, enviar, borrar, sincronizar ni subir archivos. Solo navega y mira.
- Si algo necesita un componente o patrón que no está en el sistema de diseño, detente y propónlo.

Al terminar, entrega:
- la salida real de npm run lint y npm run build en web/, y de pytest tests/architecture -q;
- capturas de la página de referencia y de la navegación (menú de módulos abierto, sub-navegación y menú en celular) a 1440 y 390 px;
- una captura de cada módulo sin migrar dentro de la navegación nueva, para confirmar que siguen funcionando;
- la lista de diferencias con las láminas y por qué;
- git status --short.
```

## Prompt de fase (1 a 10)

Llena `Fase`, `Módulo`, `Páginas` y `Referencia visual` con la fila de la tabla.

```text
No ejecutes git commit, git stash, git clean, git reset, git checkout, git switch ni git restore.

Fase: [NÚMERO] de docs/design-system/PROMPT-MIGRACION-PLATAFORMA.md
Módulo: [MÓDULO]
Páginas: [RUTAS]
Referencia visual: [IMÁGENES DE LA TABLA]
Objetivo: migrar estas páginas al sistema de diseño Cabina clara sin cambiar lo que hacen. La fase 0 y las fases anteriores ya están hechas. Reutiliza la navegación, el encabezado de página, los componentes de web/src/shared/ui/ y el tema de gráficas que ya existen.

Antes de escribir código:
1. Lee:
   - AGENTS.md;
   - docs/architecture/target-architecture.md (sección 10);
   - la guía del módulo en docs/modules/ si existe;
   - docs/design-system/ completo (README.md, 01 a 05).
2. Mira las láminas docs/design-system/img/01 a 08 y la referencia visual de esta fase.
3. Toma capturas de "antes" de cada página a 1440 y 390 px.
4. Haz un inventario de cada página:
   - componentes que usa;
   - hooks y llamadas a la API (endpoint, parámetros y caché de React Query);
   - acciones que cambian datos (guardar, aprobar, enviar, subir, borrar, sincronizar);
   - permisos;
   - filtros y su estado en la URL;
   - exportaciones;
   - claves de i18n.
5. Responde con un plan de diseño por página:
   - plantilla de 04-plantillas-de-pagina.md (tablero, lista con detalle, operación en vivo o formulario por pasos);
   - secciones con título (título, columna y tarjetas que agrupa, 04 §1.1);
   - las 4 tarjetas KPI (cuáles, variante y periodo de comparación);
   - tablas (fija o dinámica, columnas, filtros y acciones);
   - gráficas (tipo y series);
   - estados de carga, vacío y error;
   - qué componentes de shared/ui reutilizas y cuáles faltan;
   - qué archivos mueves a web/src/features/<modulo>/ y cuáles quedan.
   Si un dato o una acción de hoy no tiene lugar en el diseño nuevo, dilo. No lo quites sin mi aprobación.
6. Espera mi aprobación.

Reglas de migración:
- Lo que hace la página no cambia:
  - mismos datos, endpoints, parámetros, permisos, filtros, exportaciones y acciones;
  - mismos textos de negocio (solo cambian a Title Case los títulos).
  Si algo necesita un cambio en el backend, detente y propónlo.
- web/src/app/platform/.../page.tsx solo compone. Los componentes que rediseñas pasan a web/src/features/<modulo>/components/. Los hooks y los clientes de la API pasan a web/src/features/<modulo>/ sin cambiar su lógica.
- No borres componentes viejos en esta fase. Al final, lista cuáles quedaron sin uso.
- Solo tokens de Cabina clara (vía Tailwind). Nada de colores, tamaños ni sombras sueltos. La página migrada no usa clases ni variables del tema Ledger.
- Secciones con título según 04 §1.1. Una página de lista con una sola tabla no lleva título de sección.
- Tablas con encabezado tinta + amarillo, identificadores en mono, montos a la derecha en 600, estado con insignia y fila seleccionada en amarillo al 12% con barra izquierda.
- Gráficas con el tema de ECharts de la fase 0, leyenda en el encabezado de la tarjeta.
- Toda tabla, gráfica y KPI tiene estados de carga (skeleton), vacío (motivo y siguiente paso) y error (qué falló y cómo reintentar).
- El frontend solo da formato a las cifras, no calcula. Formatos de 05-contenido-y-accesibilidad.md.
- Todos los textos en web/src/i18n/translations.ts (EN predeterminado y ES), títulos en Title Case.
- Accesibilidad:
  - foco visible amarillo y uso completo con teclado;
  - aria-label en botones de solo ícono;
  - contraste 4.5:1.
- Sin librerías nuevas. No cambies la API, AGENTS.md, la arquitectura ni tests/architecture.
- La API local lee la base de producción. Durante la revisión no pulses guardar, aprobar, enviar, borrar, sincronizar ni subir archivos. Para ver los estados de carga, vacío y error, bloquea o retrasa la petición desde las herramientas del navegador; no dejes atajos en el código.
- Las capturas tienen datos reales: no las subas a ningún servicio externo.
- Si una pantalla necesita un componente o patrón que no está en el sistema de diseño, detente y propónlo.

Al terminar, entrega:
- capturas de antes y después de cada página a 1440 y 390 px, y de sus estados de carga, vacío y error;
- la confirmación, acción por acción del inventario, de que cada dato, filtro, exportación y acción sigue presente (sin ejecutar las que cambian datos);
- la salida real de npm run lint y npm run build en web/, y de pytest tests/architecture -q y pytest -q;
- la lista de diferencias con las láminas y la referencia, y por qué;
- los componentes viejos que quedaron sin uso, sin borrarlos;
- git status --short.
```

## Prompt de cierre (fase 11)

```text
No ejecutes git commit, git stash, git clean, git reset, git checkout, git switch ni git restore.

Fase: 11 (cierre) de docs/design-system/PROMPT-MIGRACION-PLATAFORMA.md
Objetivo: terminar la migración de /platform/* a Cabina clara. Hay que retirar el tema Ledger, el menú lateral y los componentes viejos sin uso, hacer una revisión final completa y actualizar la documentación. No se agregan funciones.

Antes de cambiar nada:
1. Lee AGENTS.md, docs/architecture/target-architecture.md, docs/design-system/ completo y DEPLOY.md.
2. Responde con:
   a. Las páginas de /platform/* que todavía usan clases o variables Ledger, ModulePageHeader, AppSidebar o componentes viejos. Si queda alguna, detente: hay que migrarla antes.
   b. Un inventario de código viejo: cada archivo de web/src/components/ (platform, finance, kpi y otros) con quién lo importa, clasificado en "sin uso: borrar", "usado: conservar" o "usado solo por código viejo: borrar junto con él".
   c. CSS sin uso: el tema Ledger ([data-theme="ledger"]), finance-grid.css y las clases de globals.css y tailwind.config.js que ya nadie usa. No toques los estilos de la página pública (Grafito).
   d. Claves de translations.ts sin uso, en EN y ES.
3. Espera mi aprobación de la lista antes de borrar.

Después de mi aprobación:
1. Borra solo lo aprobado. Después de borrar, busca de nuevo los imports rotos.
2. Revisión final de todas las páginas de /platform/*:
   - 1440, 1366, 768 y 390 px, en EN y en ES, sin desborde horizontal;
   - navegación completa con teclado;
   - consola sin errores ni advertencias de React;
   - Lighthouse de Accessibility de 90 o más en cada página;
   - estados de carga, vacío y error en una página de cada módulo.
   Corrige lo que falle.
3. Documentación:
   - en docs/design-system/README.md, quita la nota de convivencia con Ledger y anota la fecha en que terminó la migración;
   - actualiza docs/modules/ de cada módulo migrado con la estructura en web/src/features/<modulo>/;
   - en PROMPT-MIGRACION-PLATAFORMA.md, marca todas las fases como hechas.
   No cambies AGENTS.md, la arquitectura ni tests/architecture.
4. Despliegue (no despliegues):
   - lista los pasos de DEPLOY.md para publicar (reconstruir la imagen web);
   - propón mensajes de commit en inglés, uno por fase o por módulo, cada uno con su lista de archivos;
   - no incluyas data/, reports/, design-proposals/ ni trabajos ajenos a la migración.

Reglas:
- La API local lee la base de producción. No pulses acciones que cambien datos.
- Sin librerías nuevas. Las capturas no salen a servicios externos.

Al terminar, entrega:
- los archivos borrados y los conservados con su motivo;
- la salida real de npm run lint y npm run build en web/, y de pytest tests/architecture -q y pytest -q;
- capturas de una página por módulo a 1440 y 390 px;
- los resultados de Lighthouse;
- los diffs de la documentación;
- los pasos de despliegue y los commits propuestos;
- git status --short.
```
