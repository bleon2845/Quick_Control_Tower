-- Permite Num nulo para Expenses y otros tipos QBO sin documento.
ALTER TABLE quickbooks
    ALTER COLUMN num DROP NOT NULL;
