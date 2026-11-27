"use client";

import { useCallback, useState } from "react";
import { Download, Loader2 } from "lucide-react";
import {
  exportTableToCsv,
  needsFullDatasetExport,
  resolveExportColumns,
} from "@/lib/exportTableCsv";

type TableCsvExportButtonProps = {
  rows: Record<string, unknown>[];
  columns: string[];
  totalRows?: number;
  downloadFilename?: string;
  fetchAllRows?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  normalizeFinance?: boolean;
  className?: string;
};

export default function TableCsvExportButton({
  rows,
  columns,
  totalRows,
  downloadFilename = "export.csv",
  fetchAllRows,
  normalizeFinance = false,
  className = "btn-secondary px-3 py-1.5 text-xs",
}: TableCsvExportButtonProps) {
  const [exporting, setExporting] = useState(false);

  const handleDownload = useCallback(async () => {
    if (!rows.length && !totalRows) return;

    setExporting(true);
    try {
      let exportRows = rows;

      if (fetchAllRows && needsFullDatasetExport(totalRows, rows.length)) {
        const controller = new AbortController();
        exportRows = await fetchAllRows(controller.signal);
      }

      if (!exportRows.length) return;

      await exportTableToCsv({
        columns: resolveExportColumns(exportRows, columns),
        rows: exportRows,
        filename: downloadFilename,
        normalizeFinance,
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      console.error("CSV export failed", error);
    } finally {
      setExporting(false);
    }
  }, [columns, downloadFilename, fetchAllRows, normalizeFinance, rows, totalRows]);

  const disabled = exporting || (rows.length === 0 && (totalRows ?? 0) === 0);

  return (
    <button
      type="button"
      onClick={handleDownload}
      disabled={disabled}
      className={`inline-flex items-center gap-1 disabled:cursor-not-allowed disabled:opacity-50 ${className}`}
      aria-busy={exporting}
    >
      {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
      CSV
    </button>
  );
}
