CREATE OR REPLACE VIEW kpi_in_full_order AS
SELECT
    UPPER(BTRIM(customer)) AS customer,
    BTRIM(order_number) AS order_number,
    COUNT(*)::integer AS sku_count,
    MIN(report_date) AS first_report_date,
    MAX(updated_at) AS updated_at
FROM kpi_in_full_novedad
WHERE BTRIM(COALESCE(order_number, '')) <> ''
GROUP BY UPPER(BTRIM(customer)), BTRIM(order_number);
