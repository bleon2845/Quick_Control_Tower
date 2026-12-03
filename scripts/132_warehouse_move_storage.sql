-- Propósito: mover catálogo de ubicaciones y foto diaria de Storage a capas.
--   public.warehouse_location         → warehouse.location
--   public.warehouse_storage_location → analytics.storage_location_snapshot
-- Riesgo: medio. SET SCHEMA AccessExclusiveLock breve.
--   Fuera de 06:25 UTC (sync_warehouse_storage), orders :00 y BI Smart 01:00.
--   Nadie pulse sync de ubicaciones en Storage durante el deploy.
-- Reversa (DROP VIEW primero):
--   DROP VIEW IF EXISTS public.warehouse_location;
--   DROP VIEW IF EXISTS public.warehouse_storage_location;
--   ALTER TABLE warehouse.location RENAME TO warehouse_location;
--   ALTER TABLE warehouse.warehouse_location SET SCHEMA public;
--   ALTER TABLE analytics.storage_location_snapshot RENAME TO warehouse_storage_location;
--   ALTER TABLE analytics.warehouse_storage_location SET SCHEMA public;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  is_view boolean;
BEGIN
  CREATE SCHEMA IF NOT EXISTS warehouse;
  CREATE SCHEMA IF NOT EXISTS analytics;

  -- warehouse_location → warehouse.location
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'warehouse_location' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('warehouse.location') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('warehouse.location') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe warehouse.location pero public.warehouse_location no es VIEW';
  ELSIF to_regclass('public.warehouse_location') IS NOT NULL AND is_view
        AND to_regclass('warehouse.location') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.warehouse_location es VIEW sin warehouse.location';
  ELSIF to_regclass('public.warehouse_location') IS NOT NULL AND NOT is_view
        AND to_regclass('warehouse.location') IS NULL THEN
    ALTER TABLE public.warehouse_location SET SCHEMA warehouse;
    ALTER TABLE warehouse.warehouse_location RENAME TO location;
  END IF;

  IF to_regclass('warehouse.location') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.warehouse_location AS
      SELECT * FROM warehouse.location
    $v$;
  END IF;

  -- warehouse_storage_location → analytics.storage_location_snapshot
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'warehouse_storage_location' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.storage_location_snapshot') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.storage_location_snapshot') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.storage_location_snapshot pero public.warehouse_storage_location no es VIEW';
  ELSIF to_regclass('public.warehouse_storage_location') IS NOT NULL AND is_view
        AND to_regclass('analytics.storage_location_snapshot') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.warehouse_storage_location es VIEW sin analytics.storage_location_snapshot';
  ELSIF to_regclass('public.warehouse_storage_location') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.storage_location_snapshot') IS NULL THEN
    ALTER TABLE public.warehouse_storage_location SET SCHEMA analytics;
    ALTER TABLE analytics.warehouse_storage_location RENAME TO storage_location_snapshot;
  END IF;

  IF to_regclass('analytics.storage_location_snapshot') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.warehouse_storage_location AS
      SELECT * FROM analytics.storage_location_snapshot
    $v$;
  END IF;
END $$;
