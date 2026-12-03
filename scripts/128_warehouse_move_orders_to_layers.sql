-- Propósito: mover orders list/namevalues/analytics a staging/analytics y vistas en public.
--   public.mintsoft_orders_list            → staging.mintsoft_order_line
--   public.mintsoft_orders_namevalues_list → staging.mintsoft_order_namevalue
--   public.mintsoft_orders_analytics       → analytics.order_line
-- Riesgo: medio. SET SCHEMA toma AccessExclusiveLock breve. Fuera del job de órdenes :00.
--   SET LOCAL lock_timeout = '5s' evita esperas largas. Estado inconsistente → RAISE.
-- Reversa (tras DROP VIEW):
--   ALTER TABLE staging.mintsoft_order_line RENAME TO mintsoft_orders_list;
--   ALTER TABLE staging.mintsoft_orders_list SET SCHEMA public;
--   ALTER TABLE staging.mintsoft_order_namevalue RENAME TO mintsoft_orders_namevalues_list;
--   ALTER TABLE staging.mintsoft_orders_namevalues_list SET SCHEMA public;
--   ALTER TABLE analytics.order_line RENAME TO mintsoft_orders_analytics;
--   ALTER TABLE analytics.mintsoft_orders_analytics SET SCHEMA public;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  list_is_view boolean;
  nv_is_view boolean;
  analytics_is_view boolean;
BEGIN
  -- mintsoft_orders_list → staging.mintsoft_order_line
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'mintsoft_orders_list' AND c.relkind = 'v'
  ) INTO list_is_view;

  IF to_regclass('staging.mintsoft_order_line') IS NOT NULL AND list_is_view THEN
    NULL;
  ELSIF to_regclass('staging.mintsoft_order_line') IS NOT NULL AND NOT list_is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe staging.mintsoft_order_line pero public.mintsoft_orders_list no es VIEW';
  ELSIF to_regclass('public.mintsoft_orders_list') IS NOT NULL AND list_is_view
        AND to_regclass('staging.mintsoft_order_line') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.mintsoft_orders_list es VIEW sin staging.mintsoft_order_line';
  ELSIF to_regclass('public.mintsoft_orders_list') IS NOT NULL AND NOT list_is_view
        AND to_regclass('staging.mintsoft_order_line') IS NULL THEN
    ALTER TABLE public.mintsoft_orders_list SET SCHEMA staging;
    ALTER TABLE staging.mintsoft_orders_list RENAME TO mintsoft_order_line;
  END IF;

  IF to_regclass('staging.mintsoft_order_line') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_orders_list AS
      SELECT * FROM staging.mintsoft_order_line
    $v$;
  END IF;

  -- mintsoft_orders_namevalues_list → staging.mintsoft_order_namevalue
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'mintsoft_orders_namevalues_list' AND c.relkind = 'v'
  ) INTO nv_is_view;

  IF to_regclass('staging.mintsoft_order_namevalue') IS NOT NULL AND nv_is_view THEN
    NULL;
  ELSIF to_regclass('staging.mintsoft_order_namevalue') IS NOT NULL AND NOT nv_is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe staging.mintsoft_order_namevalue pero public.mintsoft_orders_namevalues_list no es VIEW';
  ELSIF to_regclass('public.mintsoft_orders_namevalues_list') IS NOT NULL AND nv_is_view
        AND to_regclass('staging.mintsoft_order_namevalue') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.mintsoft_orders_namevalues_list es VIEW sin staging.mintsoft_order_namevalue';
  ELSIF to_regclass('public.mintsoft_orders_namevalues_list') IS NOT NULL AND NOT nv_is_view
        AND to_regclass('staging.mintsoft_order_namevalue') IS NULL THEN
    ALTER TABLE public.mintsoft_orders_namevalues_list SET SCHEMA staging;
    ALTER TABLE staging.mintsoft_orders_namevalues_list RENAME TO mintsoft_order_namevalue;
  END IF;

  IF to_regclass('staging.mintsoft_order_namevalue') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_orders_namevalues_list AS
      SELECT * FROM staging.mintsoft_order_namevalue
    $v$;
  END IF;

  -- mintsoft_orders_analytics → analytics.order_line
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'mintsoft_orders_analytics' AND c.relkind = 'v'
  ) INTO analytics_is_view;

  IF to_regclass('analytics.order_line') IS NOT NULL AND analytics_is_view THEN
    NULL;
  ELSIF to_regclass('analytics.order_line') IS NOT NULL AND NOT analytics_is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe analytics.order_line pero public.mintsoft_orders_analytics no es VIEW';
  ELSIF to_regclass('public.mintsoft_orders_analytics') IS NOT NULL AND analytics_is_view
        AND to_regclass('analytics.order_line') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.mintsoft_orders_analytics es VIEW sin analytics.order_line';
  ELSIF to_regclass('public.mintsoft_orders_analytics') IS NOT NULL AND NOT analytics_is_view
        AND to_regclass('analytics.order_line') IS NULL THEN
    ALTER TABLE public.mintsoft_orders_analytics SET SCHEMA analytics;
    ALTER TABLE analytics.mintsoft_orders_analytics RENAME TO order_line;
  END IF;

  IF to_regclass('analytics.order_line') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.mintsoft_orders_analytics AS
      SELECT * FROM analytics.order_line
    $v$;
  END IF;
END $$;
