-- Speeds the Quotes vs Booked join (primus_quotes.cost_quote_id = primus_shipments.cost_quote_id).
CREATE INDEX IF NOT EXISTS idx_primus_shipments_cost_quote_id
    ON primus_shipments (cost_quote_id);
