# Prompt para crear un módulo nuevo

Copiar el bloque completo en un agente nuevo (Cursor o Claude Code) y llenar los campos entre corchetes.

```text
No ejecutes git commit, git stash, git clean, git reset, git checkout, git switch ni git restore.

Módulo: [NOMBRE]
Objetivo: [QUÉ NECESITO]
Pantallas: [LISTA DE VISTAS: tablero, lista con detalle, formulario por pasos…]

Antes de escribir código:
1. Lee AGENTS.md, docs/architecture/target-architecture.md y la guía del módulo en docs/modules/.
2. Lee el sistema de diseño completo en docs/design-system/:
   - README.md y tokens.css;
   - 01-fundamentos.md (color, tipografía, espaciado, radios, sombras, íconos);
   - 02-navegacion.md (barra superior, menú de módulo en panel blanco, sub-navegación);
   - 03-componentes.md (botones, campos, insignias, tarjetas KPI, tablas, gráficas, estados);
   - 04-plantillas-de-pagina.md (tablero, lista con detalle, operación en vivo, formulario por pasos);
   - 05-contenido-y-accesibilidad.md (Title Case, formato de cifras y fechas, accesibilidad).
3. Abre y mira las láminas de docs/design-system/img/ (01 a 08). Son el estándar visual: tu resultado debe verse igual.
4. Responde con:
   - arquitectura: ubicación, capas, casos de uso, archivos a crear o cambiar, tablas y esquema, dependencias con otros módulos, pruebas y riesgos;
   - diseño: plantilla de página que usa cada pantalla, secciones de cada página (título, columna y tarjetas que agrupa), tarjetas KPI (cuáles, variante y periodo de comparación), tablas (fija o dinámica, columnas, filtros y acciones), gráficas (tipo y series), estados de carga, vacío y error, y componentes de web/src/shared/ui/ que reutilizas o que faltan.
5. Espera mi aprobación.

Reglas de arquitectura:
- Módulo de negocio: `qct/modules/<modulo>/`. Agente de IA: `services/automations/<nombre>/` con las mismas capas.
- Frontend nuevo: `web/src/features/<modulo>/`.
- Usa `SqlUnitOfWork` y `qct.core.db`. No crees engines nuevos.
- `publish()` falla a propósito hasta la Fase 2. Si necesitas otro módulo, llámalo por su `api.py`.
- Tablas nuevas: nunca en `public`. Entrégalas como migración numerada, idempotente y con permisos y reversa. No la apliques.
- No cambies AGENTS.md, la arquitectura ni tests/architecture.
- Las pruebas no se conectan a RDS. Si necesitas una base real, usa un contenedor desechable.
- Si algo no se puede hacer respetando la arquitectura, detente y propón un ADR.

Reglas de diseño (Cabina clara):
- Usa solo los tokens de tokens.css (vía Tailwind). Nada de colores, tamaños ni sombras sueltos.
- Componentes sin lógica de negocio en `web/src/shared/ui/`; los del módulo en `web/src/features/<modulo>/components/`. Reutiliza antes de crear.
- Esqueleto de página: barra superior flotante, sub-navegación, h1 de 22 px en Title Case con subtítulo, acciones a la derecha (periodo, secundario y como máximo un botón principal amarillo), fila de 4 KPI y cuerpo según la plantilla.
- Secciones (Titled Sections, lámina 08 y 04-plantillas-de-pagina.md §1.1): el cuerpo se divide en secciones con título h2 de 17 px 600 fuera de las tarjetas, marca amarilla de 4 × 18 px, contador o insignia opcional, línea de 1 px y enlace a la página de detalle. Las tarjetas de cada sección llevan h3 de 13.5 px 600 que nombra su contenido. Columna principal 1fr + lateral de 520 px, 12 px entre tarjetas, 16 px entre columnas y 26 px entre filas de secciones.
- Tarjetas KPI: ícono en caja de 28 px, variación contra el periodo anterior, valor de 28 px, línea de tendencia o dato del mes anterior al pie; solo la primera destacada en amarillo.
- Tablas: encabezado tinta #1F232A, títulos de columna en #E6E8EB en una sola fila y solo el borde inferior en #FDD402. Si no caben, desplazamiento horizontal. Columnas en el orden de la API. Identificadores en mono, montos a la derecha en 600, estado con insignia (texto + color), fila seleccionada en amarillo al 12% con barra izquierda. Las dinámicas llevan vistas con contador, búsqueda, filtros como chips, columnas, densidad, exportar, acciones masivas, orden y paginación.
- Gráficas: amarillo para el periodo actual o serie principal, #3A3F47 para la comparación, rojo punteado para la meta; leyenda en el encabezado de la tarjeta y solo líneas guía horizontales.
- Toda tabla, gráfica y KPI tiene estados de carga (skeleton), vacío (motivo y siguiente paso) y error (qué falló y cómo reintentar).
- Textos de la interfaz en inglés por defecto con traducción en `web/src/i18n/translations.ts`. Títulos en Title Case. Cifras con el formato de 05-contenido-y-accesibilidad.md; el frontend solo da formato, no calcula.
- Accesibilidad: foco visible amarillo, uso completo con teclado, `aria-label` en botones de solo ícono, contraste 4.5:1.
- Si una pantalla necesita un componente o patrón que no está en el sistema de diseño, detente y propónlo antes de inventarlo.

Al terminar, entrega:
- la salida real de `pytest tests/architecture -q` y `pytest -q`;
- la salida de `cd web && npm run lint` y `npm run build`;
- capturas de cada pantalla en escritorio (1440 px) y celular (390 px), con los estados de carga, vacío y error;
- una lista de las desviaciones del sistema de diseño, si las hay, y por qué;
- el SQL pendiente y `git status --short`.
```
