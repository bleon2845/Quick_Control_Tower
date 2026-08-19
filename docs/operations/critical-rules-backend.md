# Reglas críticas y tablas de comportamiento — Backend

## Deals (`bigin_deal`)

| Situación | Resultado |
|-----------|------------|
| `zoho_id` no existe en BD | `INSERT` |
| `zoho_id` existe | `UPDATE` completo (incluye etapas terminales). |
| `Stage` distinto al valor previo en BD | `INSERT` en `bigin_deal_stage_history` antes del upsert. |
| Tras el lote de upserts | `TRUNCATE` + repoblación de `bigin_deal_analytics`. |

Lista congelada de deals: **ya no aplica** (se eliminó `BIGIN_FROZEN_STAGES` en el ETL de deals).

## Actividades (`bigin_activity`)

| Situación | Resultado |
|-----------|------------|
| Nueva clave `(activity_module, zoho_id)` | `INSERT`. |
| Existe y `status` **no** congelado | `UPDATE` (más columnas promovidas + `payload`). |
| Existe y `status` congelado | No se aplica el `SET` (fila intacta). |

Lista: `BIGIN_ACTIVITY_FROZEN_STATUSES` o defaults (`Completed`, `Cancelled`, …).

## Payload JSON (activities)

- `_sanitize_for_json` + `json.dumps(..., allow_nan=False)` garantiza JSON válido para `jsonb`.
- Escalares NA (`NaN`, `NaT`, `pd.NA`) → `null`.

## OAuth Bigin

- Token en **caché por proceso** hasta cerca de `expires_in`.
- Demasiados `POST` refresh seguidos → error Zoho “too many requests”; mitigado por caché.

## Retries

- No hay reintentos automáticos genéricos en `BaseApiService` ni en ETL Bigin.
- ASN/Orders: fallo en un `client_id` → log y continúa con el siguiente.

## Validaciones

- **Loader:** `validate_columns` contra lista requerida en páginas que suben CSV.
- **ETL:** excepción si API devuelve error o falta `data` en JSON esperado.
- **Columnas promovidas activities:** nombres SQL deben coincidir con `^[a-z][a-z0-9_]*$`.

## Prorrateos y reglas de negocio en KPIs

- La lógica de **prorrateo / días hábiles / umbrales por tipo** vive principalmente en `services/columns.py` (p.ej. `add_business_days_diff_column`, `add_on_time_status_column`, umbrales por `TYPE`) y en `services/out_analysis.py` / `services/asn_analysis.py` para agregaciones y resúmenes.
- Al cambiar umbrales o calendarios de festivos, revisar esas funciones y los tests si existen.

## Congelación: riesgo de negocio

Si en Zoho se **reabre** un deal o actividad cerrada, la BD puede quedar desalineada hasta ajustar la condición `WHERE` del upsert o limpiar manualmente la fila.
