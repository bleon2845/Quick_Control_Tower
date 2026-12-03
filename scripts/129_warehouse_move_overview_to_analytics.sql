-- Propósito: mover Operational Overview a analytics y vistas en public.
--   public.mintsoft_orders_new                     → analytics.overview_order_line
--   public.operational_overview_snapshot_run       → analytics.overview_snapshot_run
--   public.operational_overview_snapshot_section   → analytics.overview_snapshot_section
--   public.operational_overview_snapshot_order     → analytics.overview_snapshot_order
--   public.operational_overview_snapshot_status    → analytics.overview_snapshot_status
-- Riesgo: alto operativo. SET SCHEMA toma AccessExclusiveLock breve.
--   Fuera del job :00, follow-up :15 y correo :20/:45. lock_timeout 5s.
--   Estado inconsistente → RAISE. Escritores TRUNCATE deben desplegarse juntos.
-- Reversa (DROP VIEW primero; hijos de snapshot antes que run):
--   DROP VIEW IF EXISTS public.operational_overview_snapshot_status;
--   DROP VIEW IF EXISTS public.operational_overview_snapshot_section;
--   DROP VIEW IF EXISTS public.operational_overview_snapshot_order;
--   DROP VIEW IF EXISTS public.operational_overview_snapshot_run;
--   DROP VIEW IF EXISTS public.mintsoft_orders_new;
--   ALTER TABLE analytics.overview_snapshot_status RENAME TO operational_overview_snapshot_status;
--   ALTER TABLE analytics.operational_overview_snapshot_status SET SCHEMA public;
--   ALTER TABLE analytics.overview_snapshot_section RENAME TO operational_overview_snapshot_section;
--   ALTER TABLE analytics.operational_overview_snapshot_section SET SCHEMA public;
--   ALTER TABLE analytics.overview_snapshot_order RENAME TO operational_overview_snapshot_order;
--   ALTER TABLE analytics.operational_overview_snapshot_order SET SCHEMA public;
--   ALTER TABLE analytics.overview_snapshot_run RENAME TO operational_overview_snapshot_run;
--   ALTER TABLE analytics.operational_overview_snapshot_run SET SCHEMA public;
--   ALTER TABLE analytics.overview_order_line RENAME TO mintsoft_orders_new;
--   ALTER TABLE analytics.mintsoft_orders_new SET SCHEMA public;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  is_view boolean;
BEGIN
  -- mintsoft_orders_new → analytics.overview_order_line
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'mintsoft_orders_new' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.overview_order_line') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.overview_order_line') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.overview_order_line pero public.mintsoft_orders_new no es VIEW';
  ELSIF to_regclass('public.mintsoft_orders_new') IS NOT NULL AND is_view
        AND to_regclass('analytics.overview_order_line') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.mintsoft_orders_new es VIEW sin analytics.overview_order_line';
  ELSIF to_regclass('public.mintsoft_orders_new') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.overview_order_line') IS NULL THEN
    ALTER TABLE public.mintsoft_orders_new SET SCHEMA analytics;
    ALTER TABLE analytics.mintsoft_orders_new RENAME TO overview_order_line;
  END IF;

  IF to_regclass('analytics.overview_order_line') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_orders_new AS
      SELECT * FROM analytics.overview_order_line
    $v$;
  END IF;

  -- operational_overview_snapshot_run → analytics.overview_snapshot_run
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'operational_overview_snapshot_run' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.overview_snapshot_run') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.overview_snapshot_run') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.overview_snapshot_run pero public.operational_overview_snapshot_run no es VIEW';
  ELSIF to_regclass('public.operational_overview_snapshot_run') IS NOT NULL AND is_view
        AND to_regclass('analytics.overview_snapshot_run') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.operational_overview_snapshot_run es VIEW sin analytics.overview_snapshot_run';
  ELSIF to_regclass('public.operational_overview_snapshot_run') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.overview_snapshot_run') IS NULL THEN
    ALTER TABLE public.operational_overview_snapshot_run SET SCHEMA analytics;
    ALTER TABLE analytics.operational_overview_snapshot_run RENAME TO overview_snapshot_run;
  END IF;

  IF to_regclass('analytics.overview_snapshot_run') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.operational_overview_snapshot_run AS
      SELECT * FROM analytics.overview_snapshot_run
    $v$;
  END IF;

  -- operational_overview_snapshot_section → analytics.overview_snapshot_section
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'operational_overview_snapshot_section' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.overview_snapshot_section') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.overview_snapshot_section') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.overview_snapshot_section pero public.operational_overview_snapshot_section no es VIEW';
  ELSIF to_regclass('public.operational_overview_snapshot_section') IS NOT NULL AND is_view
        AND to_regclass('analytics.overview_snapshot_section') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.operational_overview_snapshot_section es VIEW sin analytics.overview_snapshot_section';
  ELSIF to_regclass('public.operational_overview_snapshot_section') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.overview_snapshot_section') IS NULL THEN
    ALTER TABLE public.operational_overview_snapshot_section SET SCHEMA analytics;
    ALTER TABLE analytics.operational_overview_snapshot_section RENAME TO overview_snapshot_section;
  END IF;

  IF to_regclass('analytics.overview_snapshot_section') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.operational_overview_snapshot_section AS
      SELECT * FROM analytics.overview_snapshot_section
    $v$;
  END IF;

  -- operational_overview_snapshot_order → analytics.overview_snapshot_order
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'operational_overview_snapshot_order' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.overview_snapshot_order') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.overview_snapshot_order') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.overview_snapshot_order pero public.operational_overview_snapshot_order no es VIEW';
  ELSIF to_regclass('public.operational_overview_snapshot_order') IS NOT NULL AND is_view
        AND to_regclass('analytics.overview_snapshot_order') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.operational_overview_snapshot_order es VIEW sin analytics.overview_snapshot_order';
  ELSIF to_regclass('public.operational_overview_snapshot_order') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.overview_snapshot_order') IS NULL THEN
    ALTER TABLE public.operational_overview_snapshot_order SET SCHEMA analytics;
    ALTER TABLE analytics.operational_overview_snapshot_order RENAME TO overview_snapshot_order;
  END IF;

  IF to_regclass('analytics.overview_snapshot_order') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.operational_overview_snapshot_order AS
      SELECT * FROM analytics.overview_snapshot_order
    $v$;
  END IF;

  -- operational_overview_snapshot_status → analytics.overview_snapshot_status
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'operational_overview_snapshot_status' AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('analytics.overview_snapshot_status') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('analytics.overview_snapshot_status') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.overview_snapshot_status pero public.operational_overview_snapshot_status no es VIEW';
  ELSIF to_regclass('public.operational_overview_snapshot_status') IS NOT NULL AND is_view
        AND to_regclass('analytics.overview_snapshot_status') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.operational_overview_snapshot_status es VIEW sin analytics.overview_snapshot_status';
  ELSIF to_regclass('public.operational_overview_snapshot_status') IS NOT NULL AND NOT is_view
        AND to_regclass('analytics.overview_snapshot_status') IS NULL THEN
    ALTER TABLE public.operational_overview_snapshot_status SET SCHEMA analytics;
    ALTER TABLE analytics.operational_overview_snapshot_status RENAME TO overview_snapshot_status;
  END IF;

  IF to_regclass('analytics.overview_snapshot_status') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.operational_overview_snapshot_status AS
      SELECT * FROM analytics.overview_snapshot_status
    $v$;
  END IF;
END $$;
