-- Propósito: dejar quickbooks con PK en id e índices (date, entity) y (num),
--   igual que services/finance_db.py::_migrate_quickbooks_entity_date_sync.
-- Riesgo: medio en bases viejas cuya PK era num. En esquemas creados con 026 no hace cambios.
-- Reversa: no se restaura la PK en num (pérdida de id). Solo documentar.

DO $$
DECLARE
    pk_cols text[];
BEGIN
    IF to_regclass('public.quickbooks') IS NULL THEN
        RETURN;
    END IF;

    SELECT array_agg(a.attname::text ORDER BY array_position(c.conkey, a.attnum))
    INTO pk_cols
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (c.conkey)
    WHERE n.nspname = 'public'
      AND t.relname = 'quickbooks'
      AND c.contype = 'p';

    IF pk_cols = ARRAY['num']::text[] THEN
        ALTER TABLE public.quickbooks ADD COLUMN IF NOT EXISTS id BIGSERIAL;
        ALTER TABLE public.quickbooks DROP CONSTRAINT quickbooks_pkey;
        ALTER TABLE public.quickbooks ADD PRIMARY KEY (id);
    END IF;

    -- Dentro del bloque: si la tabla no existe, la migración no falla.
    CREATE INDEX IF NOT EXISTS idx_quickbooks_date_entity
        ON public.quickbooks (date, entity);

    CREATE INDEX IF NOT EXISTS idx_quickbooks_num
        ON public.quickbooks (num);
END
$$;
