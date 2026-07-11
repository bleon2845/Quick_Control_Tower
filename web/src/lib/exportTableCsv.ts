const WORKER_THRESHOLD = 50;

import {
  buildCsv,
  CSV_UTF8_BOM,
  normalizeFinanceCsvRows,
  resolveExportColumns,
} from "@/lib/csvFormat";

export { formatCsvCell, buildCsv, resolveExportColumns } from "@/lib/csvFormat";

export const EXPORT_PAGE_SIZE = 200;

export function downloadCsvFile(csv: string, filename: string): void {
  const blob = new Blob([CSV_UTF8_BOM + csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export async function exportTableToCsv({
  columns,
  rows,
  filename,
  normalizeFinance = false,
}: {
  columns: string[];
  rows: Record<string, unknown>[];
  filename: string;
  normalizeFinance?: boolean;
}): Promise<void> {
  if (!rows.length) return;

  const exportRows = normalizeFinance ? normalizeFinanceCsvRows(rows) : rows;
  const exportColumns = resolveExportColumns(exportRows, columns);

  if (typeof Worker !== "undefined" && exportRows.length >= WORKER_THRESHOLD) {
    await new Promise<void>((resolve, reject) => {
      const worker = new Worker(new URL("@/workers/csvExport.worker.ts", import.meta.url));
      worker.onmessage = (event: MessageEvent<{ type: string; csv: string }>) => {
        if (event.data.type === "result") {
          downloadCsvFile(event.data.csv, filename);
          worker.terminate();
          resolve();
        }
      };
      worker.onerror = (error) => {
        worker.terminate();
        reject(error);
      };
      worker.postMessage({ type: "export", columns: exportColumns, rows: exportRows });
    });
    return;
  }

  downloadCsvFile(buildCsv(exportColumns, exportRows), filename);
}

export async function fetchAllTablePages<TRow extends Record<string, unknown>>(
  totalRows: number,
  fetchPage: (
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<{ rows: TRow[] }>,
  signal: AbortSignal,
): Promise<TRow[]> {
  if (totalRows <= 0) return [];

  const pageSize = EXPORT_PAGE_SIZE;
  const totalPages = Math.ceil(totalRows / pageSize);
  const allRows: TRow[] = [];

  for (let page = 1; page <= totalPages; page += 1) {
    const response = await fetchPage(page, pageSize, signal);
    allRows.push(...response.rows);
    if (signal.aborted) {
      throw new DOMException("Aborted", "AbortError");
    }
  }

  return allRows;
}

export function needsFullDatasetExport(totalRows: number | undefined, loadedRows: number): boolean {
  return totalRows != null && totalRows > loadedRows;
}
