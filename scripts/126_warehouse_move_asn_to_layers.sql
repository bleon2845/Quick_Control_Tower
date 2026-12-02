-- Propósito: mover ASN list/analytics a staging/analytics y dejar vistas en public.
--   public.mintsoft_asn_list      → staging.mintsoft_asn_line
--   public.mintsoft_asn_analytics → analytics.asn_line
-- Riesgo: medio. SET SCHEMA toma AccessExclusiveLock breve. Correr fuera del ETL ASN.
--   SET LOCAL lock_timeout = '5s' evita esperas largas.
-- Reversa (por tabla, tras DROP VIEW):
--   DROP VIEW IF EXISTS public.mintsoft_asn_list;
--   ALTER TABLE staging.mintsoft_asn_line RENAME TO mintsoft_asn_list;
--   ALTER TABLE staging.mintsoft_asn_list SET SCHEMA public;
--   DROP VIEW IF EXISTS public.mintsoft_asn_analytics;
--   ALTER TABLE analytics.asn_line RENAME TO mintsoft_asn_analytics;
--   ALTER TABLE analytics.mintsoft_asn_analytics SET SCHEMA public;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  list_is_view boolean;
  analytics_is_view boolean;
BEGIN
  -- mintsoft_asn_list → staging.mintsoft_asn_line
  SELECT EXISTS (
    SELECT 1
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relname = 'mintsoft_asn_list'
      AND c.relkind = 'v'
  ) INTO list_is_view;

  IF to_regclass('staging.mintsoft_asn_line') IS NOT NULL AND list_is_view THEN
    NULL; -- ya movido
  ELSIF to_regclass('public.mintsoft_asn_list') IS NOT NULL AND NOT list_is_view
        AND to_regclass('staging.mintsoft_asn_line') IS NULL THEN
    ALTER TABLE public.mintsoft_asn_list SET SCHEMA staging;
    ALTER TABLE staging.mintsoft_asn_list RENAME TO mintsoft_asn_line;
  END IF;

  IF to_regclass('staging.mintsoft_asn_line') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_asn_list AS
      SELECT * FROM staging.mintsoft_asn_line
    $v$;
  END IF;

  -- mintsoft_asn_analytics → analytics.asn_line
  SELECT EXISTS (
    SELECT 1
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relname = 'mintsoft_asn_analytics'
      AND c.relkind = 'v'
  ) INTO analytics_is_view;

  IF to_regclass('analytics.asn_line') IS NOT NULL AND analytics_is_view THEN
    NULL;
  ELSIF to_regclass('public.mintsoft_asn_analytics') IS NOT NULL AND NOT analytics_is_view
        AND to_regclass('analytics.asn_line') IS NULL THEN
    ALTER TABLE public.mintsoft_asn_analytics SET SCHEMA analytics;
    ALTER TABLE analytics.mintsoft_asn_analytics RENAME TO asn_line;
  END IF;

  IF to_regclass('analytics.asn_line') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_asn_analytics AS
      SELECT * FROM analytics.asn_line
    $v$;
  END IF;
END $$;
