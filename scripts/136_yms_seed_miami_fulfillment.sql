-- Propósito: seed del sitio Miami Fulfillment (15 muelles + rampa, Lun–Vie 08:00–15:00),
--            cierres desde finance_holidays y clientes desde mintsoft_client.
-- Riesgo: bajo. Solo INSERT idempotente. No pisa ventanas ni clientes ya existentes.
-- Reversa:
--   DELETE FROM yms.site_closure WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-FUL');
--   DELETE FROM yms.operating_window WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-FUL');
--   DELETE FROM yms.dock WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-FUL');
--   DELETE FROM yms.site WHERE code = 'MIA-FUL';
--   -- clientes seeded: DELETE FROM yms.client WHERE mintsoft_client_id IS NOT NULL;
-- No toca Miami In & Out (migración posterior).

SET LOCAL lock_timeout = '5s';

INSERT INTO yms.site (code, name, timezone, mode)
VALUES ('MIA-FUL', 'Miami Fulfillment', 'America/New_York', 'mintsoft_wms')
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name;

WITH site AS (
    SELECT id FROM yms.site WHERE code = 'MIA-FUL'
),
docks (code, name, kind, sort_order) AS (
    VALUES
        ('D-01', 'Dock 1', 'dock', 10),
        ('D-02', 'Dock 2', 'dock', 20),
        ('D-03', 'Dock 3', 'dock', 30),
        ('D-04', 'Dock 4', 'dock', 40),
        ('D-05', 'Dock 5', 'dock', 50),
        ('D-06', 'Dock 6', 'dock', 60),
        ('D-07', 'Dock 7', 'dock', 70),
        ('D-08', 'Dock 8', 'dock', 80),
        ('D-09', 'Dock 9', 'dock', 90),
        ('D-10', 'Dock 10', 'dock', 100),
        ('D-11', 'Dock 11', 'dock', 110),
        ('D-12', 'Dock 12', 'dock', 120),
        ('D-13', 'Dock 13', 'dock', 130),
        ('D-14', 'Dock 14', 'dock', 140),
        ('D-15', 'Dock 15', 'dock', 150),
        ('RAMP-01', 'Ramp (oversized)', 'ramp', 160)
)
INSERT INTO yms.dock (site_id, code, name, direction, kind, sort_order)
SELECT site.id, docks.code, docks.name, 'both', docks.kind, docks.sort_order
FROM site
CROSS JOIN docks
ON CONFLICT (site_id, code) DO NOTHING;

WITH site AS (
    SELECT id FROM yms.site WHERE code = 'MIA-FUL'
),
windows (weekday) AS (
    VALUES (0), (1), (2), (3), (4)
)
INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at)
SELECT site.id, windows.weekday, TIME '08:00', TIME '15:00'
FROM site
CROSS JOIN windows
ON CONFLICT (site_id, weekday) DO NOTHING;

DO $$
BEGIN
    IF to_regclass('public.finance_holidays') IS NOT NULL THEN
        INSERT INTO yms.site_closure (site_id, closed_on, reason, source)
        SELECT
            s.id,
            h.holiday_date,
            COALESCE(NULLIF(TRIM(h.description), ''), 'US holiday'),
            'us_holiday'
        FROM yms.site s
        CROSS JOIN public.finance_holidays h
        WHERE s.code = 'MIA-FUL'
          AND h.holiday_date >= CURRENT_DATE
        ON CONFLICT (site_id, closed_on) DO NOTHING;
    END IF;
END $$;

DO $$
BEGIN
    IF to_regclass('public.mintsoft_client') IS NOT NULL THEN
        INSERT INTO yms.client (shortname, name, mintsoft_client_id)
        SELECT
            TRIM(c.short_name),
            COALESCE(NULLIF(TRIM(c.name), ''), TRIM(c.short_name)),
            c.mintsoft_id
        FROM public.mintsoft_client c
        WHERE c.active = 'Y'
          AND NULLIF(TRIM(c.short_name), '') IS NOT NULL
        ON CONFLICT ((lower(shortname))) DO NOTHING;
    END IF;
END $$;
