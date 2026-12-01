# Users

Administración de cuentas de la plataforma.

**Ruta:** `/platform/settings/users`  
**Página:** `web/src/app/platform/settings/users/page.tsx`  
**Componente:** `web/src/features/users/components/UsersDesk.tsx`  
**API:** `apiListAdminUsers`, `apiCreateAdminUser`, `apiUpdateAdminUser`, `apiResendAdminInvite`, `apiListAdminProfiles`, `apiListActiveClients`  
**Permiso:** `users`. Sin ese permiso la página no administra cuentas.

## Qué hace

Lista usuarios, alta, edición, reenvío de invitación y asignación de perfil. Si el perfil es de cliente, pide `clientShortname`.

Campos del formulario: nombre, apellido, correo (solo en alta), perfil y cliente cuando aplica.

## Diseño

La página vive en `web/src/features/users/` con piel Cabina. El alta y la edición siguen en el modal. El botón de alta usa `btn-primary`.
