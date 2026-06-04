-- Renombra BL históricos (prefijo INGRESO) a nombres canónicos del resumen financiero.
UPDATE budget SET bl = 'TRANSFER' WHERE bl = 'INGRESO TRANSFER';
UPDATE budget SET bl = 'DEDICATED' WHERE bl = 'INGRESO DEDICATED';
UPDATE budget SET bl = 'DRAYAGE' WHERE bl = 'INGRESO DRAYAGE';
UPDATE budget SET bl = 'LTL' WHERE bl = 'INGRESO INTERSTATE LTL';
UPDATE budget SET bl = 'FTL' WHERE bl = 'INGRESO INTERSTATE FTL';
UPDATE budget SET bl = 'WH QUICK' WHERE bl = 'INGRESO BODEGA QUICK';

UPDATE quickbooks_analytics SET bl = 'TRANSFER' WHERE bl = 'INGRESO TRANSFER';
UPDATE quickbooks_analytics SET bl = 'DEDICATED' WHERE bl = 'INGRESO DEDICATED';
UPDATE quickbooks_analytics SET bl = 'DRAYAGE' WHERE bl = 'INGRESO DRAYAGE';
UPDATE quickbooks_analytics SET bl = 'LTL' WHERE bl = 'INGRESO INTERSTATE LTL';
UPDATE quickbooks_analytics SET bl = 'FTL' WHERE bl = 'INGRESO INTERSTATE FTL';
UPDATE quickbooks_analytics SET bl = 'WH QUICK' WHERE bl = 'INGRESO BODEGA QUICK';
