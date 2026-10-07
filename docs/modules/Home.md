# Home

Página de entrada después del login.

**Ruta:** `/platform`  
**Redirect:** `/dashboard` → `/platform`  
**Componente:** `web/src/app/platform/page.tsx`

## Comportamiento

- Usuario `company`: saludo con el correo y el nombre del perfil (`ModulePageHeader`). Un panel indica usar el menú para Inbound u Outbound.
- Usuario `client`: redirección a `/platform/customer-kpi/inbound`.

No hay grilla de módulos ni indicadores de “Needs attention” o sincronización: no existe un endpoint para eso.

## Diseño

El encabezado sigue [page-ui.md](../platform/page-ui.md) (`ModulePageHeader`, fondo paper). El panel inferior aún usa la clase `glass-card`; bajo `data-theme="ledger"` esa clase es superficie blanca con borde `ledger-rule`.
