"use client";

import { memo, type ReactNode } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";

type FinanceTablePanelProps = {
  title: string;
  totalRows: number;
  rows: Record<string, unknown>[];
  columns: string[];
  downloadFilename: string;
  fetchAllRowsForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  normalizeFinance?: boolean;
  open: boolean;
  onToggle: () => void;
  fixed?: boolean;
  loading?: boolean;
  error?: string | null;
  children?: ReactNode;
};

function FinanceTablePanelInner({
  title,
  totalRows,
  rows,
  columns,
  downloadFilename,
  fetchAllRowsForExport,
  normalizeFinance = false,
  open,
  onToggle,
  fixed = false,
  loading = false,
  error = null,
  children,
}: FinanceTablePanelProps) {
  return (
    <div
      className={`ops-table-panel overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80 shadow-lg shadow-black/30 backdrop-blur-sm${fixed ? " mb-6" : " mb-3"}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {title}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {totalRows.toLocaleString()} rows
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={rows}
            columns={columns}
            totalRows={totalRows}
            downloadFilename={downloadFilename}
            fetchAllRows={fetchAllRowsForExport}
            normalizeFinance={normalizeFinance}
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
          {!fixed && (
            <button
              type="button"
              onClick={onToggle}
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
              aria-expanded={open}
            >
              {open ? (
                <>
                  <ChevronUp className="h-4 w-4" aria-hidden />
                  Hide
                </>
              ) : (
                <>
                  <ChevronDown className="h-4 w-4" aria-hidden />
                  Show
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {(open || fixed) && (
        <div className="ops-table-panel-body px-3 py-3 sm:px-4 sm:py-4">
          {loading && rows.length === 0 && (
            <div className="flex h-24 items-center justify-center">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
            </div>
          )}
          {error && <p className="text-sm text-red-300">{error}</p>}
          {children}
        </div>
      )}
    </div>
  );
}

export default memo(FinanceTablePanelInner);
