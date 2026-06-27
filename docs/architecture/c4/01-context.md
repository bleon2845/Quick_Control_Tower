# C4 Level 1 — System Context

## Propósito

Quick Control Tower es la plataforma corporativa de **BlueJay / Quick** para centralizar analítica operativa (WMS Mintsoft), comercial (Zoho Bigin), tarifas (EasyPost), inventario y finanzas. Usuarios **internos** acceden al suite completo; **clientes externos** ven solo KPIs de su compañía asignada.

## Diagrama de contexto

```mermaid
flowchart TB
    subgraph people [Personas]
        Staff[Usuario interno<br/>operaciones / finanzas / IT]
        Client[Usuario cliente externo<br/>portal KPIs]
        Admin[Administrador<br/>crea usuarios en BD]
    end

    subgraph qct [Quick Control Tower]
        Platform[Plataforma web QCT<br/>landing + dashboards + auth 2FA]
    end

    subgraph external [Sistemas externos]
        Mintsoft[Mintsoft WMS API]
        Bigin[Zoho Bigin CRM]
        EasyPost[EasyPost Rates API]
        BISmart[BI Smart PostgreSQL]
        SMTP[Servidor SMTP corporativo]
    end

    Staff --> Platform
    Client --> Platform
    Admin --> Platform

    Platform --> Mintsoft
    Platform --> Bigin
    Platform --> EasyPost
    Platform --> BISmart
    Platform --> SMTP
```

## Actores

| Actor | Objetivo | Acceso |
|-------|----------|--------|
| Usuario interno (`company`) | KPIs, finanzas, inventario, rates, comercial | Menú completo tras login 2FA |
| Usuario cliente (`client`) | Ver desempeño inbound/outbound de su marca | Solo `client_shortname` asignado |
| Administrador | Alta de usuarios, revisión de login log | SQL / scripts; futuro panel admin |
| Scheduler (sistema) | Sincronizar datos hacia PostgreSQL | Sin UI |

## Requisitos de seguridad (contexto)

- Autenticación con **contraseña + código email (2FA)**.
- Bloqueo tras 3 intentos fallidos (15 min).
- **Audit log** de eventos de login (`app_login_log`).
- HTTPS y cookies seguras en producción.

## Fuera de alcance (este nivel)

- Detalle de contenedores Docker → [02-containers.md](02-containers.md)
- Módulos Python internos → [03-components.md](03-components.md)
