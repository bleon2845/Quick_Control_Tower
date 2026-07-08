-- Migra esquema mintsoft_orders_new → columnas Operational Overview actuales + PK.
DROP TABLE IF EXISTS mintsoft_orders_new;

CREATE TABLE mintsoft_orders_new (
    "CLIENT_ID"               INTEGER NOT NULL,
    "ORDER_ID"                INTEGER NOT NULL,
    "ORDER_ITEM_ID"           INTEGER NOT NULL DEFAULT 0,
    "CLIENTSHORTNAME"         TEXT,
    "ORDERNUMBER"             TEXT,
    "ORDER_STATUS_NAME"       TEXT,
    "ITEM_SKU"                NUMERIC(18, 4),
    "ITEM_QUANTITY"           NUMERIC(18, 4),
    "ATNEWDATE"               TIMESTAMPTZ,
    "ORDERDATE"               TIMESTAMPTZ,
    "PICKINGSTARTTIME"        TIMESTAMPTZ,
    "PICKINGFINISHTIME"       TIMESTAMPTZ,
    "PICKINGUSER"             TEXT,
    "REQUIREDDELIVERYDATE"    TIMESTAMPTZ,
    "REQUIREDDESPATCHDATE"    TIMESTAMPTZ,
    "DESPATCHDATE"            TIMESTAMPTZ,
    "DESPATCHEDBYUSER"        TEXT,
    "LASTUPDATED"             TIMESTAMPTZ,

    PRIMARY KEY ("CLIENT_ID", "ORDER_ID", "ORDER_ITEM_ID")
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_ordernumber
    ON mintsoft_orders_new ("ORDERNUMBER");

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_orderdate
    ON mintsoft_orders_new ("ORDERDATE");
