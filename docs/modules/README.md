# Módulos — documentación detallada

Un archivo por módulo (UI, API y backend juntos). La interfaz de cada módulo migrado está en `web/src/features/<modulo>/`. `web/src/components/` ya no existe.

| Módulo | Documento | Ruta UI |
|--------|-----------|---------|
| Landing (página pública antes del login) | [Landing.md](Landing.md) | `/` |
| Quotes (cotización pública de flete) | [Quotes.md](Quotes.md) | `/quotes` |
| Activar cuenta | [SetupPassword.md](SetupPassword.md) | `/auth/setup-password` |
| Home | [Home.md](Home.md) | `/platform` |
| Inbound (ASN / recepciones) | [Inbound.md](Inbound.md) | `/platform/customer-kpi/inbound` |
| Outbound (pedidos / despachos) | [Outbound.md](Outbound.md) | `/platform/customer-kpi/outbound` |
| Customer KPI — Settings (IN FULL) | [CustomerKpiSettings.md](CustomerKpiSettings.md) | `/platform/customer-kpi/settings` |
| Warehouse (Operational Overview) | [Warehouse.md](Warehouse.md) | `/platform/operational-overview` |
| YMS — Yard & Docks (citas y muelles) | [YMS.md](YMS.md) | `/platform/warehouse/yms` |
| Finances | [Finances.md](Finances.md) | `/platform/finances/dashboard` |
| Commercial | [Commercial.md](Commercial.md) | `/platform/commercial/dashboard` |
| Transport (Primus shipments) | [Transport.md](Transport.md) | `/platform/brokerage/dashboard` |
| Rates EasyPost | [RatesEasypost.md](RatesEasypost.md) | `/platform/rates` |
| Users | [Users.md](Users.md) | `/platform/settings/users` |
| ETL Scheduler | [ETLScheduler.md](ETLScheduler.md) | contenedor `scheduler` |
| Automatizaciones con IA (en diseño) | [Automations.md](Automations.md) | por definir |

**Complementos:** [database-backend.md](../reference/database-backend.md) · [platform-web-ui.md](../reference/platform-web-ui.md) · [internal-relationships-ui-api-backend.md](../reference/internal-relationships-ui-api-backend.md)
