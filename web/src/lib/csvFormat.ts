/** Excel on Windows expects UTF-8 with BOM (utf-8-sig). */
export const CSV_UTF8_BOM = "\uFEFF";

export type CsvExportMessage = {
  type: "export";
  columns: string[];
  rows: Record<string, unknown>[];
};

export type CsvExportResult = {
  type: "result";
  csv: string;
};

/** RFC 4180 cell formatting — quote commas, quotes, CR/LF. */
export function formatCsvCell(value: unknown): string {
  if (value == null) return "";
  const text = String(value);
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
}

/** Parse European finance display amounts like "$ 1.733" → 1733. */
export function parseFinanceDisplayAmount(text: string): number | null {
  let cleaned = text.trim();
  if (!cleaned || cleaned === "—" || cleaned === "-") return null;
  if (cleaned.startsWith("$")) cleaned = cleaned.slice(1).trim();
  if (!cleaned) return null;

  if (/^\d{1,3}(\.\d{3})+$/.test(cleaned)) {
    return Number(cleaned.replace(/\./g, ""));
  }
  if (cleaned.includes(",")) {
    const normalized = cleaned.replace(/\./g, "").replace(",", ".");
    const parsed = Number(normalized);
    return Number.isNaN(parsed) ? null : parsed;
  }
  const parsed = Number(cleaned);
  return Number.isNaN(parsed) ? null : parsed;
}

/** Normalize finance table display strings for CSV (locale amounts and growth %). */
export function normalizeFinanceCsvValue(value: unknown): string | number {
  if (value == null) return "";
  if (typeof value === "number") return value;

  const text = String(value).trim();
  if (!text || text === "—" || text === "-") return "";

  if (text.endsWith("%")) {
    const pctText = text.slice(0, -1).trim().replace(",", ".");
    const parsed = Number(pctText);
    return Number.isNaN(parsed) ? text : parsed;
  }

  const amount = parseFinanceDisplayAmount(text);
  if (amount != null) return amount;
  return text;
}

export function normalizeFinanceCsvRows(
  rows: Record<string, unknown>[],
): Record<string, unknown>[] {
  return rows.map((row) => {
    const normalized: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(row)) {
      normalized[key] = normalizeFinanceCsvValue(value);
    }
    return normalized;
  });
}

export function buildCsv(columns: string[], rows: Record<string, unknown>[]): string {
  const header = columns.map((column) => formatCsvCell(column)).join(",");
  const body = rows
    .map((row) => columns.map((column) => formatCsvCell(row[column])).join(","))
    .join("\r\n");
  return [header, body].join("\r\n");
}

export function resolveExportColumns(
  rows: Record<string, unknown>[],
  fallbackColumns: string[] = [],
): string[] {
  if (fallbackColumns.length > 0) return fallbackColumns;

  const ordered: string[] = [];
  const seen = new Set<string>();

  for (const row of rows) {
    for (const key of Object.keys(row)) {
      if (!seen.has(key)) {
        seen.add(key);
        ordered.push(key);
      }
    }
  }

  return ordered;
}
