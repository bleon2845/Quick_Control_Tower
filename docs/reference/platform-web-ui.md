# Plataforma web — UI (Next.js)

La UI del proyecto es **Next.js 15** (`web/`) con API **FastAPI** (`api/`).

## Rutas (`/platform`)

| Módulo | Ruta | API |
|--------|------|-----|
| Landing | `/` | — |
| Quotes | `/quotes` | `/api/quotes/*` |
| Activar cuenta | `/auth/setup-password` | `/api/auth/setup-password` |
| Home | `/platform` (`/dashboard` redirige aquí) | — |
| Customer KPI — Inbound | `/platform/customer-kpi/inbound` | `/api/kpi/*` |
| Customer KPI — Outbound | `/platform/customer-kpi/outbound` | `/api/kpi/*` |
| Customer KPI — Settings (IN FULL) | `/platform/customer-kpi/settings` | `/api/kpi/in-full/*` |
| Warehouse | `/platform/operational-overview` | `/api/operational-overview/*` |
| Finances — índice | `/platform/finances` → dashboard | — |
| Finances — Dashboard | `/platform/finances/dashboard` | `/api/finance/*` |
| Finances — Billing | `/platform/finances/billing` | `/api/finance/*` |
| Finances — Settings | `/platform/finances/settings` | `/api/finance/*` |
| Commercial | `/platform/commercial` → `/platform/commercial/dashboard` | `/api/commercial/*` |
| Transport | `/platform/brokerage` → `/platform/brokerage/dashboard` | `/api/brokerage/*` |
| Rates EasyPost | `/platform/rates` | `/api/rates/*` |
| Users | `/platform/settings/users` | admin users |

Tema de la plataforma autenticada: `data-theme="ledger"` en `AppShell`. Estándar visual: [page-ui.md](../platform/page-ui.md).

## Autenticación

- Login y 2FA: modal en la landing (`LoginModal`) → `POST /api/auth/login` + `/verify-2fa`
- Activación de cuenta: `/auth/setup-password` → `POST /api/auth/setup-password` (correo + código de invitación + contraseña)
- Administración de usuarios: `/platform/settings/users` (permiso `users`)
- Rol **company**: acceso a todos los módulos anteriores, incluido Customer KPI Settings
- Rol **client**: solo Customer KPI (Inbound/Outbound filtrado por cliente; sin Settings)

## Desarrollo local

```bash
.\scripts\dev-enterprise.ps1
# web: http://localhost:3000
# api: http://localhost:8000/api/docs
```

## Código relevante

| Área | Ubicación |
|------|-----------|
| Páginas | `web/src/app/platform/**` |
| Componentes | `web/src/components/**` |
| Cliente API | `web/src/lib/api.ts` |
| Routers | `api/app/routers/` |
| Servicios API | `api/app/services/` |
| Lógica compartida | `services/` (Python) |

## Documentación por módulo

Guías detalladas en [modules/](../modules/README.md):

- [Landing.md](../modules/Landing.md)
- [Quotes.md](../modules/Quotes.md)
- [SetupPassword.md](../modules/SetupPassword.md)
- [Home.md](../modules/Home.md)
- [Inbound.md](../modules/Inbound.md)
- [CustomerKpiSettings.md](../modules/CustomerKpiSettings.md)
- [Users.md](../modules/Users.md)
- [Outbound.md](../modules/Outbound.md)
- [Warehouse.md](../modules/Warehouse.md)
- [Finances.md](../modules/Finances.md)
- [Commercial.md](../modules/Commercial.md)
- [Transport.md](../modules/Transport.md)
- [RatesEasypost.md](../modules/RatesEasypost.md)
- [ETLScheduler.md](../modules/ETLScheduler.md)
