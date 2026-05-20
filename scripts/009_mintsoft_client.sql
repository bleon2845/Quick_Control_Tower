-- Catálogo de clientes Mintsoft (GET /api/Client). Sincronización diaria.
CREATE TABLE IF NOT EXISTS mintsoft_client (
    mintsoft_id                   integer PRIMARY KEY,

    short_name                    text,
    name                          text,
    code                          text,
    brand_name                    text,
    contact_name                  text,
    contact_number                text,
    contact_email                 text,
    address_line1                 text,
    address_line2                 text,
    address_line3                 text,
    town                          text,
    county                        text,
    postcode                      text,
    ppi_number                    text,
    vat_number                    text,
    eori_number                   text,
    ukims_number                  text,
    voec_number                   text,
    default_mid_code              text,
    vat_exempt                    boolean,
    ni_eori_number                text,
    ioss_number                   text,
    country_id                    integer,
    currency_id                   integer,
    packaging_instructions        text,
    active                        text,
    on_stop                       boolean,
    accounting_integration_type   text,
    customer_registration_number  text,
    last_updated                  timestamptz,
    last_updated_by_user          text,

    payload                       jsonb,
    db_updated_at                 timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_client_active
    ON mintsoft_client (active);

CREATE INDEX IF NOT EXISTS idx_mintsoft_client_active_y
    ON mintsoft_client (mintsoft_id)
    WHERE active = 'Y';

CREATE INDEX IF NOT EXISTS idx_mintsoft_client_short_name
    ON mintsoft_client (short_name);
