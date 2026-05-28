-- Inventario cargado desde página Inventory (snapshot por archivo).
CREATE TABLE IF NOT EXISTS inventory_upload_run (
    id              BIGSERIAL PRIMARY KEY,
    source_filename TEXT NOT NULL,
    file_hash       TEXT NOT NULL,
    row_count       INTEGER NOT NULL DEFAULT 0,
    uploaded_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_inventory_upload_run_uploaded
    ON inventory_upload_run (uploaded_at DESC);

CREATE INDEX IF NOT EXISTS idx_inventory_upload_run_hash
    ON inventory_upload_run (file_hash);

-- Snapshot de filas del archivo de inventario (un run -> muchas filas).
CREATE TABLE IF NOT EXISTS inventory_upload_row (
    id                  BIGSERIAL PRIMARY KEY,
    inventory_upload_id BIGINT NOT NULL REFERENCES inventory_upload_run(id) ON DELETE CASCADE,
    row_num             INTEGER NOT NULL,
    location            TEXT NOT NULL,
    sku                 TEXT NOT NULL,
    cases               NUMERIC NOT NULL DEFAULT 0,
    units               NUMERIC NOT NULL DEFAULT 0,
    pallet_qty          NUMERIC NOT NULL DEFAULT 0,
    loaded_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_inventory_upload_row_upload
    ON inventory_upload_row (inventory_upload_id, row_num);

CREATE INDEX IF NOT EXISTS idx_inventory_upload_row_location_sku
    ON inventory_upload_row (inventory_upload_id, location, sku);

-- Validaciones capturadas por pistoleo (registro histórico).
CREATE TABLE IF NOT EXISTS inventory_scan_validation (
    id                  BIGSERIAL PRIMARY KEY,
    inventory_upload_id BIGINT REFERENCES inventory_upload_run(id) ON DELETE SET NULL,
    scanned_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    location            TEXT NOT NULL,
    sku                 TEXT NOT NULL,
    cases               NUMERIC NOT NULL DEFAULT 0,
    units               NUMERIC NOT NULL DEFAULT 0,
    pallet_qty          NUMERIC NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_inventory_scan_validation_scanned
    ON inventory_scan_validation (scanned_at DESC);

CREATE INDEX IF NOT EXISTS idx_inventory_scan_validation_upload
    ON inventory_scan_validation (inventory_upload_id, scanned_at DESC);
