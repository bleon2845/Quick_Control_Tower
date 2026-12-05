-- Propósito: seed idempotente del sitio Miami In & Out (crossdock).
-- Riesgo: bajo. Solo INSERT. Copia cierres futuros desde MIA-FUL si existe.
-- Reversa:
--   DELETE FROM yms.site_closure WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-IO');
--   DELETE FROM yms.operating_window WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-IO');
--   DELETE FROM yms.dock WHERE site_id = (SELECT id FROM yms.site WHERE code = 'MIA-IO');
--   DELETE FROM yms.site WHERE code = 'MIA-IO';

SET LOCAL lock_timeout = '5s';

INSERT INTO yms.site (
    code, name, timezone, mode,
    min_appointment_minutes, duration_step_minutes
)
VALUES (
    'MIA-IO', 'Miami In & Out', 'America/New_York', 'crossdock',
    30, 30
)
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name,
    mode = EXCLUDED.mode,
    timezone = EXCLUDED.timezone;

WITH site AS (
    SELECT id FROM yms.site WHERE code = 'MIA-IO'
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
    SELECT id FROM yms.site WHERE code = 'MIA-IO'
),
windows (weekday) AS (
    VALUES (0), (1), (2), (3), (4)
)
INSERT INTO yms.operating_window (site_id, weekday, opens_at, closes_at)
SELECT site.id, windows.weekday, TIME '08:00', TIME '15:00'
FROM site
CROSS JOIN windows
ON CONFLICT (site_id, weekday) DO NOTHING;

INSERT INTO yms.site_closure (site_id, closed_on, reason, source, created_by)
SELECT
    io.id,
    c.closed_on,
    c.reason,
    c.source,
    c.created_by
FROM yms.site io
JOIN yms.site ful ON ful.code = 'MIA-FUL'
JOIN yms.site_closure c ON c.site_id = ful.id
WHERE io.code = 'MIA-IO'
  AND c.closed_on >= CURRENT_DATE
ON CONFLICT (site_id, closed_on) DO NOTHING;
