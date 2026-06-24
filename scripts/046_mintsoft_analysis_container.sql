-- ASN pendientes (asn_status_name <> BOOKEDIN) unidos a cartón más reciente por producto.
CREATE TABLE IF NOT EXISTS mintsoft_analysis_container (
    client_id                   integer NOT NULL,
    asn_id                      integer NOT NULL,
    asn_item_id                 integer NOT NULL DEFAULT 0,

    item_productid              integer,
    client_short_name           text,
    po_reference                text,
    asn_status_name             text,
    item_sku                    text,
    item_name                   text,
    item_quantityexpected       numeric,
    item_quantitybooked         numeric,
    item_quantityreceieved      numeric,
    estimated_delivery          timestamptz,
    booked_in_date              timestamptz,

    carton_id                   integer,
    carton_quantity             numeric,
    carton_height               numeric,
    carton_width                numeric,
    carton_depth                numeric,
    carton_weight               numeric,
    carton_barcode              text,
    carton_last_updated         timestamptz,
    pallet_sizes                jsonb,
    units_per_pallet            numeric,
    calc_quantity_units         numeric,
    calc_total_cartons          integer,
    calc_mono_pallets           integer,
    calc_cartons_per_mono_pallet numeric,
    calc_remainder_units        numeric,
    calc_remainder_cartons      integer,
    asn_mono_pallets_total      integer,
    asn_multi_pallets           integer,

    analysis_row                jsonb NOT NULL,
    refreshed_at                timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, asn_id, asn_item_id)
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_analysis_container_status
    ON mintsoft_analysis_container (asn_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_analysis_container_client
    ON mintsoft_analysis_container (client_short_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_analysis_container_product
    ON mintsoft_analysis_container (item_productid);
