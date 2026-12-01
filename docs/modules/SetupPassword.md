# Setup password

Activación de una cuenta invitada. Está fuera de `AppShell`, así que no usa `data-theme="ledger"`.

**Ruta:** `/auth/setup-password`  
**Query:** `email` opcional, precarga el campo.  
**Página:** `web/src/app/auth/setup-password/page.tsx`  
**Componente:** `web/src/features/auth/components/SetupPasswordPage.tsx`  
**API:** `POST /api/auth/setup-password`

## Flujo

1. El usuario llega desde el correo de invitación.
2. Ingresa correo, código, contraseña y confirmación (mínimo 8 caracteres).
3. Si la activación responde bien, el botón abre `LoginModal`.

## Diseño

Tarjeta oscura centrada (`bg-quick-gray-dark`, borde amarillo), título Outfit blanco e icono `ShieldCheck` o `KeyRound` sobre `#FDD402`. No comparte el chrome Ledger de la plataforma. El login cotidiano sigue siendo el modal de la landing; los códigos de desarrollo llegan a Mailpit.
