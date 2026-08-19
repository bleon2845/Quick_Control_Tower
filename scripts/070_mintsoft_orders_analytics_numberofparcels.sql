-- Copia NUMBEROFPARCELS de mintsoft_orders_list.row_payload a
-- mintsoft_orders_analytics.analytics_row (filas históricas insert-only).
-- Idempotente: solo actualiza filas que aún no tienen la clave.
-- El ETL `refresh_mintsoft_orders_analytics` ejecuta el mismo UPDATE.

UPDATE mintsoft_orders_analytics AS a
SET analytics_row = a.analytics_row || jsonb_build_object(
        'NUMBEROFPARCELS', l.row_payload->'NUMBEROFPARCELS'
    )
FROM mintsoft_orders_list AS l
WHERE a.client_id = l.client_id
  AND a.order_id = l.order_id
  AND a.order_item_id = l.order_item_id
  AND l.row_payload ? 'NUMBEROFPARCELS'
  AND jsonb_typeof(l.row_payload->'NUMBEROFPARCELS') <> 'null'
  AND NOT COALESCE(a.analytics_row ? 'NUMBEROFPARCELS', false);
