-- Propósito: mover tablas Primus/QuickApp de Brokerage a capas (§8.2).
--   public.primus_api_extract          → raw.primus_api_extract
--   public.primus_shipments            → staging.primus_shipment
--   public.primus_quotes               → staging.primus_quote
--   public.quickapp_quotes             → staging.quickapp_quote
--   public.primus_shipments_analytics  → analytics.shipment
--   public.primus_shipments_open       → analytics.shipment_open
--   public.primus_shipments_closed     → analytics.shipment_closed
--   public.primus_brokerage_sync_meta  → transport.sync_meta
-- Riesgo: medio. SET SCHEMA AccessExclusiveLock breve.
--   Fuera de primus_finance_daily 06:15, quickapp 06:20, primus_quotes 06:22 UTC;
--   también BI Smart 01:00, orders :00 y Storage 06:25.
-- Reversa (DROP VIEW public primero, luego RENAME + SET SCHEMA public):
--   DROP VIEW IF EXISTS public.primus_api_extract;
--   DROP VIEW IF EXISTS public.primus_shipments;
--   DROP VIEW IF EXISTS public.primus_quotes;
--   DROP VIEW IF EXISTS public.quickapp_quotes;
--   DROP VIEW IF EXISTS public.primus_shipments_analytics;
--   DROP VIEW IF EXISTS public.primus_shipments_open;
--   DROP VIEW IF EXISTS public.primus_shipments_closed;
--   DROP VIEW IF EXISTS public.primus_brokerage_sync_meta;
--   ALTER TABLE raw.primus_api_extract SET SCHEMA public;
--   ALTER TABLE staging.primus_shipment RENAME TO primus_shipments;
--   ALTER TABLE staging.primus_shipments SET SCHEMA public;
--   ALTER TABLE staging.primus_quote RENAME TO primus_quotes;
--   ALTER TABLE staging.primus_quotes SET SCHEMA public;
--   ALTER TABLE staging.quickapp_quote RENAME TO quickapp_quotes;
--   ALTER TABLE staging.quickapp_quotes SET SCHEMA public;
--   ALTER TABLE analytics.shipment RENAME TO primus_shipments_analytics;
--   ALTER TABLE analytics.primus_shipments_analytics SET SCHEMA public;
--   ALTER TABLE analytics.shipment_open RENAME TO primus_shipments_open;
--   ALTER TABLE analytics.primus_shipments_open SET SCHEMA public;
--   ALTER TABLE analytics.shipment_closed RENAME TO primus_shipments_closed;
--   ALTER TABLE analytics.primus_shipments_closed SET SCHEMA public;
--   ALTER TABLE transport.sync_meta RENAME TO primus_brokerage_sync_meta;
--   ALTER TABLE transport.primus_brokerage_sync_meta SET SCHEMA public;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  is_view boolean;
  old_schema text := 'public';
  old_name text;
  new_schema text;
  new_name text;
  src text;
  dest text;
  moves text[][] := ARRAY[
    ARRAY['primus_api_extract', 'raw', 'primus_api_extract'],
    ARRAY['primus_shipments', 'staging', 'primus_shipment'],
    ARRAY['primus_quotes', 'staging', 'primus_quote'],
    ARRAY['quickapp_quotes', 'staging', 'quickapp_quote'],
    ARRAY['primus_shipments_analytics', 'analytics', 'shipment'],
    ARRAY['primus_shipments_open', 'analytics', 'shipment_open'],
    ARRAY['primus_shipments_closed', 'analytics', 'shipment_closed'],
    ARRAY['primus_brokerage_sync_meta', 'transport', 'sync_meta']
  ];
  i int;
BEGIN
  CREATE SCHEMA IF NOT EXISTS raw;
  CREATE SCHEMA IF NOT EXISTS staging;
  CREATE SCHEMA IF NOT EXISTS analytics;
  CREATE SCHEMA IF NOT EXISTS transport;

  FOR i IN 1 .. array_length(moves, 1) LOOP
    old_name := moves[i][1];
    new_schema := moves[i][2];
    new_name := moves[i][3];
    src := old_schema || '.' || old_name;
    dest := new_schema || '.' || new_name;

    SELECT EXISTS (
      SELECT 1 FROM pg_class c
      JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = old_schema AND c.relname = old_name AND c.relkind = 'v'
    ) INTO is_view;

    IF to_regclass(dest) IS NOT NULL AND is_view THEN
      NULL;
    ELSIF to_regclass(dest) IS NOT NULL AND NOT is_view THEN
      RAISE EXCEPTION
        'Estado inconsistente: existe % pero %.% no es VIEW', dest, old_schema, old_name;
    ELSIF to_regclass(src) IS NOT NULL AND is_view AND to_regclass(dest) IS NULL THEN
      RAISE EXCEPTION
        'Estado inconsistente: %.% es VIEW sin %', old_schema, old_name, dest;
    ELSIF to_regclass(src) IS NOT NULL AND NOT is_view AND to_regclass(dest) IS NULL THEN
      EXECUTE format('ALTER TABLE %I.%I SET SCHEMA %I', old_schema, old_name, new_schema);
      IF old_name IS DISTINCT FROM new_name THEN
        EXECUTE format(
          'ALTER TABLE %I.%I RENAME TO %I',
          new_schema, old_name, new_name
        );
      END IF;
    END IF;

    IF to_regclass(dest) IS NOT NULL THEN
      EXECUTE format(
        'CREATE OR REPLACE VIEW %I.%I AS SELECT * FROM %I.%I',
        old_schema, old_name, new_schema, new_name
      );
    END IF;
  END LOOP;
END $$;
