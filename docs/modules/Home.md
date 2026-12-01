# Home

Página de entrada después del login.

**Ruta:** `/platform`  
**Redirect:** `/dashboard` → `/platform`  
**Página:** `web/src/app/platform/page.tsx`  
**Componente:** `web/src/features/home/components/PlatformHome.tsx`

## Comportamiento

- El saludo muestra el correo y el nombre del perfil. Las tarjetas enlazan los módulos que el usuario puede abrir.
- Usuario `client`: redirección a `/platform/customer-kpi/inbound`.
- Con permiso `users`, la sección de frescura lee `GET` del estado ETL (`["etl-status"]`, cada 60 s).

## Diseño

La página usa Cabina clara. El saludo es el correo y el perfil. Las tarjetas son enlaces a los módulos visibles. La frescura de datos solo aparece con permiso `users`.
