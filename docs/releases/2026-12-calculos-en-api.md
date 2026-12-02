# Nota para el negocio — Cálculos en la API (diciembre 2026)

Resumen de lo que cambia en pantalla al publicar la versión actual de `main`. Sin cifras reales ni nombres de clientes. Las reglas vienen de las decisiones cerradas en `docs/architecture/calculos-frontend-inventario.md` (sección 6).

## Finanzas

- El cumplimiento frente al presupuesto se pinta **verde solo desde el 100 %**. Por debajo de ese umbral el tono ya no es el de “cumplido”.
- Cuando el crecimiento es **cero**, el color pasa a **neutro** (deja de verse como alerta o como éxito).
- Las **líneas de tendencia** (facturación YTD y cotizaciones ganadas) se calculan **sin el mes en curso**. El punto del mes abierto sigue dibujándose; no entra en la pendiente.

## Comercial

- Los indicadores de cumplimiento cambian de nombre: en el resumen aparece **Team Compliance** y, en el detalle por comercial, **Avg. Rep Compliance**.
- El **total del pipeline** de cada comercial incluye lo **abierto**, lo **ganado** y lo **perdido** (antes el gráfico podía omitir lo perdido).

## Operaciones

- En el análisis **In Full**, una novedad **aprobada, pendiente o denegada** hace que esa orden **no cuente** como In Full.
- La tarjeta de **cantidad recibida** ahora tiene **color de estado** (cumple / atención / bajo), según bandas fijas.
- La **ocupación del almacén** se calcula **solo sobre racks**. Piso, muelle y otras ubicaciones del catálogo no entran en el porcentaje ni en las libres de esa tarjeta.
