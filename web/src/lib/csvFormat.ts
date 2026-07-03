/** Excel on Windows expects UTF-8 with BOM (same as Streamlit ``utf-8-sig``). */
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
