-- Órdenes Mintsoft (detalle por línea). Historial: no se borran filas (p. ej. DESPATCHED fuera del top API).
CREATE TABLE IF NOT EXISTS mintsoft_orders_list (
    client_id                   integer NOT NULL,
    order_id                    integer NOT NULL,
    order_item_id               integer NOT NULL DEFAULT 0,

    order_number                text,
    order_status_id             integer,
    order_status_name           text,
    order_date                  timestamptz,
    despatch_date               timestamptz,
    required_despatch_date      timestamptz,
    picking_finish_time         timestamptz,
    mintsoft_clientid           integer,
    client_short_name           text,
    requested_client_id         integer,
    channel_name                text,
    warehouse_id                integer,
    external_order_reference    text,
    firstname                   text,
    company_name                text,
    postcode                    text,
    town                        text,
    item_sku                    text,
    item_quantity               numeric,
    item_productid              integer,
    courier_service_id          integer,
    total_items                 numeric,

    row_payload                 jsonb NOT NULL,
    first_seen_at               timestamptz NOT NULL DEFAULT now(),
    api_last_seen_at            timestamptz NOT NULL DEFAULT now(),
    db_updated_at               timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, order_id, order_item_id)
);
