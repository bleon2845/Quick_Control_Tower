-- Propósito: mover capas mensuales KPI a analytics y novedades/overrides a warehouse.
--   8 capas *_monthly_* → analytics (mismo nombre) + VIEW public
--   kpi_in_full_novedad → warehouse.in_full_issue
--   kpi_in_full_order (VIEW) → warehouse.in_full_order (después de la tabla)
--   kpi_on_time_novedad → warehouse.on_time_issue
--   outbound_monthly_ontime_overrides → warehouse.outbound_ontime_override
-- Riesgo: medio-alto. SET SCHEMA AccessExclusiveLock breve.
--   Fuera de sync órdenes :00 y ASN; nadie edite novedades durante el deploy.
-- Reversa (vistas public primero; warehouse.in_full_order antes que in_full_issue):
--   DROP VIEW IF EXISTS public.kpi_in_full_order;
--   DROP VIEW IF EXISTS public.kpi_in_full_novedad;
--   DROP VIEW IF EXISTS public.kpi_on_time_novedad;
--   DROP VIEW IF EXISTS public.outbound_monthly_ontime_overrides;
--   (idem para las 8 capas mensuales)
--   ALTER VIEW warehouse.in_full_order RENAME TO kpi_in_full_order;
--   ALTER VIEW warehouse.kpi_in_full_order SET SCHEMA public;
--   ALTER TABLE warehouse.in_full_issue RENAME TO kpi_in_full_novedad;
--   ALTER TABLE warehouse.kpi_in_full_novedad SET SCHEMA public;
--   ALTER TABLE warehouse.on_time_issue RENAME TO kpi_on_time_novedad;
--   ALTER TABLE warehouse.kpi_on_time_novedad SET SCHEMA public;
--   ALTER TABLE warehouse.outbound_ontime_override RENAME TO outbound_monthly_ontime_overrides;
--   ALTER TABLE warehouse.outbound_monthly_ontime_overrides SET SCHEMA public;
--   ALTER TABLE analytics.<mismo_nombre> SET SCHEMA public;  -- por cada capa mensual

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
  is_view boolean;
  old_schema text;
  old_name text;
  new_schema text;
  new_name text;
  dest text;
  src text;
BEGIN
  CREATE SCHEMA IF NOT EXISTS analytics;
  CREATE SCHEMA IF NOT EXISTS warehouse;

  -- Capas mensuales: mismo nombre, solo cambia el esquema (analytics)
  FOREACH old_name IN ARRAY ARRAY[
    'inbound_monthly_kpi_archive',
    'inbound_monthly_kpi_recent',
    'inbound_monthly_ontime_archive',
    'inbound_monthly_ontime_recent',
    'outbound_monthly_kpi_archive',
    'outbound_monthly_kpi_recent',
    'outbound_monthly_ontime_archive',
    'outbound_monthly_ontime_recent'
  ]
  LOOP
    old_schema := 'public';
    new_schema := 'analytics';
    new_name := old_name;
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
      RAISE EXCEPTION 'Estado inconsistente: existe % pero %.% no es VIEW', dest, old_schema, old_name;
    ELSIF to_regclass(src) IS NOT NULL AND is_view AND to_regclass(dest) IS NULL THEN
      RAISE EXCEPTION 'Estado inconsistente: %.% es VIEW sin %', old_schema, old_name, dest;
    ELSIF to_regclass(src) IS NOT NULL AND NOT is_view AND to_regclass(dest) IS NULL THEN
      EXECUTE format('ALTER TABLE %I.%I SET SCHEMA %I', old_schema, old_name, new_schema);
    END IF;

    IF to_regclass(dest) IS NOT NULL THEN
      EXECUTE format(
        'CREATE OR REPLACE VIEW %I.%I AS SELECT * FROM %I.%I',
        old_schema, old_name, new_schema, new_name
      );
    END IF;
  END LOOP;

  -- warehouse.outbound_ontime_override
  old_name := 'outbound_monthly_ontime_overrides';
  new_name := 'outbound_ontime_override';
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = old_name AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('warehouse.outbound_ontime_override') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('warehouse.outbound_ontime_override') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe warehouse.outbound_ontime_override pero public.outbound_monthly_ontime_overrides no es VIEW';
  ELSIF to_regclass('public.outbound_monthly_ontime_overrides') IS NOT NULL AND is_view
        AND to_regclass('warehouse.outbound_ontime_override') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.outbound_monthly_ontime_overrides es VIEW sin warehouse.outbound_ontime_override';
  ELSIF to_regclass('public.outbound_monthly_ontime_overrides') IS NOT NULL AND NOT is_view
        AND to_regclass('warehouse.outbound_ontime_override') IS NULL THEN
    ALTER TABLE public.outbound_monthly_ontime_overrides SET SCHEMA warehouse;
    ALTER TABLE warehouse.outbound_monthly_ontime_overrides RENAME TO outbound_ontime_override;
  END IF;

  IF to_regclass('warehouse.outbound_ontime_override') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.outbound_monthly_ontime_overrides AS
      SELECT * FROM warehouse.outbound_ontime_override
    $v$;
  END IF;

  -- warehouse.in_full_issue (tabla; antes que la VIEW in_full_order)
  old_name := 'kpi_in_full_novedad';
  new_name := 'in_full_issue';
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = old_name AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('warehouse.in_full_issue') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('warehouse.in_full_issue') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe warehouse.in_full_issue pero public.kpi_in_full_novedad no es VIEW';
  ELSIF to_regclass('public.kpi_in_full_novedad') IS NOT NULL AND is_view
        AND to_regclass('warehouse.in_full_issue') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.kpi_in_full_novedad es VIEW sin warehouse.in_full_issue';
  ELSIF to_regclass('public.kpi_in_full_novedad') IS NOT NULL AND NOT is_view
        AND to_regclass('warehouse.in_full_issue') IS NULL THEN
    ALTER TABLE public.kpi_in_full_novedad SET SCHEMA warehouse;
    ALTER TABLE warehouse.kpi_in_full_novedad RENAME TO in_full_issue;
  END IF;

  IF to_regclass('warehouse.in_full_issue') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.kpi_in_full_novedad AS
      SELECT * FROM warehouse.in_full_issue
    $v$;
  END IF;

  -- warehouse.in_full_order (era VIEW en public; relkind v)
  IF to_regclass('warehouse.in_full_order') IS NOT NULL THEN
    NULL;
  ELSIF EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'kpi_in_full_order' AND c.relkind = 'v'
  ) AND to_regclass('warehouse.in_full_order') IS NULL THEN
    ALTER VIEW public.kpi_in_full_order SET SCHEMA warehouse;
    ALTER VIEW warehouse.kpi_in_full_order RENAME TO in_full_order;
  ELSIF EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = 'kpi_in_full_order' AND c.relkind <> 'v'
  ) THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.kpi_in_full_order existe pero no es VIEW';
  END IF;

  IF to_regclass('warehouse.in_full_order') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.kpi_in_full_order AS
      SELECT * FROM warehouse.in_full_order
    $v$;
  END IF;

  -- warehouse.on_time_issue
  old_name := 'kpi_on_time_novedad';
  new_name := 'on_time_issue';
  SELECT EXISTS (
    SELECT 1 FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relname = old_name AND c.relkind = 'v'
  ) INTO is_view;

  IF to_regclass('warehouse.on_time_issue') IS NOT NULL AND is_view THEN
    NULL;
  ELSIF to_regclass('warehouse.on_time_issue') IS NOT NULL AND NOT is_view THEN
    RAISE EXCEPTION
      'Estado inconsistente: existe warehouse.on_time_issue pero public.kpi_on_time_novedad no es VIEW';
  ELSIF to_regclass('public.kpi_on_time_novedad') IS NOT NULL AND is_view
        AND to_regclass('warehouse.on_time_issue') IS NULL THEN
    RAISE EXCEPTION
      'Estado inconsistente: public.kpi_on_time_novedad es VIEW sin warehouse.on_time_issue';
  ELSIF to_regclass('public.kpi_on_time_novedad') IS NOT NULL AND NOT is_view
        AND to_regclass('warehouse.on_time_issue') IS NULL THEN
    ALTER TABLE public.kpi_on_time_novedad SET SCHEMA warehouse;
    ALTER TABLE warehouse.kpi_on_time_novedad RENAME TO on_time_issue;
  END IF;

  IF to_regclass('warehouse.on_time_issue') IS NOT NULL THEN
    EXECUTE $v$
      CREATE OR REPLACE VIEW public.kpi_on_time_novedad AS
      SELECT * FROM warehouse.on_time_issue
    $v$;
  END IF;
END $$;
