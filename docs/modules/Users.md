# Users

Administración de cuentas de la plataforma.

**Ruta:** `/platform/settings/users`  
**Página:** `web/src/app/platform/settings/users/page.tsx`  
**Componente:** `web/src/components/settings/UsersAdminPage.tsx`  
**API:** `apiListAdminUsers`, `apiCreateAdminUser`, `apiUpdateAdminUser`, `apiResendAdminInvite`, `apiListAdminProfiles`, `apiListActiveClients`  
**Permiso:** `users`. Sin ese permiso la página no administra cuentas.

## Qué hace

Lista usuarios, alta, edición, reenvío de invitación y asignación de perfil. Si el perfil es de cliente, pide `clientShortname`.

Campos del formulario: nombre, apellido, correo (solo en alta), perfil y cliente cuando aplica.

## Diseño

El encabezado es `ModulePageHeader` (Ledger). El botón de alta usa `btn-primary` (fondo tinta, texto claro bajo el tema Ledger). Los avisos de éxito y error siguen con utilidades emerald / amber / red; el spinner de carga sigue en `text-quick-yellow`.
