-- Propósito: PK de warehouse_storage_location en (etl_date, client_id, product_in_location_id),
--   igual que services/finance_warehouse_schema.py::_ensure_storage_etl_date_pk.
-- Riesgo: medio. Puede borrar filas duplicadas (se queda la de captured_at más reciente).
--   Requiere columnas de 087/088.
-- Reversa: restaurar la PK anterior desde respaldo; no hay vuelta automática segura.

DO $$
DECLARE
    pk_name text;
    pk_cols text[];
BEGIN
    IF to_regclass('public.warehouse_storage_location') IS NULL THEN
        RETURN;
    END IF;

    SELECT c.conname
    INTO pk_name
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    WHERE n.nspname = 'public'
      AND t.relname = 'warehouse_storage_location'
      AND c.contype = 'p';

    SELECT array_agg(a.attname::text ORDER BY cols.ord)
    INTO pk_cols
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    JOIN unnest(c.conkey) WITH ORDINALITY AS cols(attnum, ord) ON true
    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = cols.attnum
    WHERE n.nspname = 'public'
      AND t.relname = 'warehouse_storage_location'
      AND c.contype = 'p';

    IF pk_cols = ARRAY['etl_date', 'client_id', 'product_in_location_id']::text[] THEN
        RETURN;
    END IF;

    DELETE FROM warehouse_storage_location AS a
    USING warehouse_storage_location AS b
    WHERE a.etl_date IS NOT NULL
      AND a.etl_date = b.etl_date
      AND a.client_id = b.client_id
      AND a.product_in_location_id = b.product_in_location_id
      AND (
        a.captured_at < b.captured_at
        OR (a.captured_at = b.captured_at AND a.ctid < b.ctid)
      );

    ALTER TABLE warehouse_storage_location ALTER COLUMN etl_date SET NOT NULL;

    IF pk_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE warehouse_storage_location DROP CONSTRAINT IF EXISTS %I',
            pk_name
        );
    END IF;

    ALTER TABLE warehouse_storage_location
        ADD PRIMARY KEY (etl_date, client_id, product_in_location_id);
END
$$;
