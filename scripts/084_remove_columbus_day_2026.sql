-- Octubre 2026 se trata como 22 días hábiles (lun–vie). El 12 oct no es festivo.
DELETE FROM finance_holidays
WHERE holiday_date = DATE '2026-10-12';
