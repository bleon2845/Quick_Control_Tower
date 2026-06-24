-- Cartón más reciente por producto (Mintsoft GET /api/Product/List + /api/Product/{id}/Cartons).
-- Una fila por (client_id, mintsoft_product_id): la caja con LastUpdated más reciente.
CREATE TABLE IF NOT EXISTS mintsoft_products_cartons (
    client_id               integer NOT NULL,
    mintsoft_product_id     integer NOT NULL,

    sku                     text,
    product_name            text,
    carton_id               integer,
    carton_quantity         numeric,
    carton_height           numeric,
    carton_width            numeric,
    carton_depth            numeric,
    carton_weight           numeric,
    carton_barcode          text,
    carton_last_updated     timestamptz,
    pallet_sizes            jsonb,

    product_payload         jsonb,
    carton_payload          jsonb NOT NULL,
    api_last_seen_at        timestamptz NOT NULL DEFAULT now(),
    db_updated_at           timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, mintsoft_product_id)
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_products_cartons_client
    ON mintsoft_products_cartons (client_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_products_cartons_sku
    ON mintsoft_products_cartons (sku);

CREATE INDEX IF NOT EXISTS idx_mintsoft_products_cartons_last_updated
    ON mintsoft_products_cartons (carton_last_updated DESC NULLS LAST);
