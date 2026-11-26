# 05. Contenido y accesibilidad

## 1. Títulos

- Los títulos de página (`h1`), de sección (`h2`), de tarjeta (`h3`), de modal, de pestaña, de vista y de opción de menú van en **Title Case**.
- Cada palabra lleva mayúscula inicial.
- Los artículos, preposiciones y conjunciones cortas van en minúscula cuando están entre palabras:
  - inglés: a, an, the, and, or, but, nor, for, on, at, to, by, of, in, vs, per, as;
  - español: a, al, de, del, el, la, las, los, lo, y, e, o, u, en, por, para, con, sin, un, una.
- La primera y la última palabra siempre llevan mayúscula: "Status In", "Sign In", "Get a Quote", "Picking by Hour", "Won vs Invoiced".
- Las siglas se conservan: KPI, FTL, LTL, ASN, YTD, AI, CRM.
- Subtítulos, ayudas, textos de botón largos y mensajes van en sentence case.

## 2. Idioma y tono

- Interfaz en inglés por defecto, con español completo. Los textos viven en `web/src/i18n/translations.ts`.
- Los nombres de botón dicen exactamente qué pasa: "Submit Quote", "Run Pre-invoice", "Export". El mismo verbo se repite en la confirmación ("Quote submitted").
- Los errores explican qué pasó y cómo resolverlo, sin disculpas: "Enter a valid email, for example name@company.com".
- Los estados vacíos invitan a actuar: "No receipts today. Schedule an ASN".
- Nada de signos de exclamación ni lenguaje de venta dentro de la plataforma.

## 3. Formato de datos

| Dato | Formato |
|---|---|
| Dinero | `$1,840` · `$214k` · `$1.84M` (sin decimales en tableros; con dos decimales en facturas) |
| Porcentaje | `96.4%`, con un decimal |
| Variación de porcentajes | `+1.3 pp` / `−0.4 pp`, con el signo menos tipográfico |
| Cifras grandes | Separador de miles: `4,812` |
| Fecha | `Nov 24, 2026`; en tablas compactas `Nov 24` |
| Hora | `10:00 AM` (inglés) · `10:00` (español) |
| Tiempo transcurrido | `12 min ago`, `yesterday` |
| Duraciones | `3.2 h`, `6.4 min`, `18 d` |
| Identificadores | Mono: `QCT-26-00412`, `SO-48211`, `ASN-58214`, `AA-02-B2` |
| Rutas | `Doral, FL → Atlanta, GA` |

El frontend no calcula valores de negocio: recibe las cifras ya calculadas de la API y solo les da formato.

## 4. Estados

Los nombres de estado son siempre los mismos en toda la plataforma y usan el color de [03-componentes.md](03-componentes.md#4-insignias-de-estado). Un estado nuevo se agrega primero a esa tabla.

## 5. Página pública

- No mostrar cifras internas de la operación: unidades en ruta, pallets, borradores o volúmenes.
- No mostrar de dónde vienen los datos, salvo en la sección de integraciones.
- Las capturas de la plataforma llevan la etiqueta "Example data" y no muestran clientes ni montos reales.

## 6. Accesibilidad

- **Contraste:** 4.5:1 para texto normal y 3:1 para texto grande y elementos gráficos. El amarillo siempre lleva texto oscuro.
- **Foco visible:** contorno amarillo de 2 px con separación de 2 px en todo elemento interactivo.
- **Teclado:**
  - todo se puede usar con teclado;
  - Esc cierra menús, modales y vistas superpuestas;
  - el foco vuelve al elemento que abrió el panel;
  - en el código de verificación, Retroceso pasa a la caja anterior.
- **Lectores de pantalla:**
  - los íconos decorativos llevan `aria-hidden`;
  - los botones de solo ícono llevan `aria-label`;
  - las pestañas usan `role="tablist"` y `aria-selected`;
  - los modales usan `aria-modal` y `aria-labelledby`;
  - los avisos que cambian usan `aria-live="polite"`.
- **Animación de puntos:** decorativa (`aria-hidden`). El título real siempre existe como texto en el HTML.
- **Movimiento reducido:** con `prefers-reduced-motion`, se desactivan la paginación animada, la rotación automática de vistas y la animación de puntos (queda la forma final).
- **Áreas táctiles:** mínimo 40 × 40 px en celular.
- **Color:** el estado nunca se comunica solo con color. La insignia siempre lleva texto.
