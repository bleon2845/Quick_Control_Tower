CREATE TABLE IF NOT EXISTS quickbooks_newcustomer_source (
    id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    source TEXT NOT NULL DEFAULT 'quickbooks'
        CHECK (source IN ('quickbooks', 'manual')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO quickbooks_newcustomer_source (id, source)
VALUES (1, 'quickbooks')
ON CONFLICT (id) DO NOTHING;
