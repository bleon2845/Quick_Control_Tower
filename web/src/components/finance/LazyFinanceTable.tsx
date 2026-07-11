"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import FinanceDataTable from "@/components/finance/FinanceDataTable";
import DataTable from "@/components/kpi/DataTable";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import type { FinanceFilterState, FinanceTableKey, FinanceTablePage } from "@/types/finance";

type LazyFinanceTableProps = {
  title: string;
  totalRows: number;
  filters: FinanceFilterState;
  table: FinanceTableKey;
  downloadFilename?: string;
  /** When true, table is always visible (no collapse toggle). */
  fixed?: boolean;
  fetchPage: (
    filters: FinanceFilterState,
    table: FinanceTableKey,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<FinanceTablePage>;
};

const PAGE_SIZE = 100;

const FINANCE_STYLED_TABLES: FinanceTableKey[] = [
  "commercial_ytd",
  "newcustomer_ytd",
  "quotes",
];

export default function LazyFinanceTable({
  title,
  totalRows,
  filters,
  table,
  downloadFilename,
  fixed = false,
  fetchPage,
}: LazyFinanceTableProps) {
  const [open, setOpen] = useState(fixed);
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [totalPages, setTotalPages] = useState(0);

  const loadPage = useCallback(
    async (targetPage: number, signal: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchPage(filters, table, targetPage, PAGE_SIZE, signal);
        setRows(res.rows as Record<string, unknown>[]);
        setTotalPages(Math.max(1, Math.ceil(res.totalRows / PAGE_SIZE)));
        setPage(res.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Failed to load table");
      } finally {
        setLoading(false);
      }
    },
    [fetchPage, filters, table],
  );

  const fetchAllRowsForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        (page, pageSize, exportSignal) => fetchPage(filters, table, page, pageSize, exportSignal),
        signal,
      ),
    [fetchPage, filters, table, totalRows],
  );

  const resolvedDownloadFilename = downloadFilename ?? `${table}.csv`;

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    loadPage(1, controller.signal);
    return () => controller.abort();
  }, [open, filters, table, loadPage]);

  if (totalRows === 0) return null;

  const tableContent = (
    <div className={fixed ? "mb-6" : "border-t border-white/5 p-4"}>
      {loading && rows.length === 0 && (
        <div className="flex h-24 items-center justify-center">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      )}
      {error && <p className="text-sm text-red-300">{error}</p>}
      {rows.length > 0 && (
        <>
          {FINANCE_STYLED_TABLES.includes(table) ? (
            <FinanceDataTable
              title={title}
              rows={rows}
              totalRows={totalRows}
              downloadFilename={resolvedDownloadFilename}
              fetchAllRowsForExport={fetchAllRowsForExport}
              normalizeFinance
            />
          ) : (
            <DataTable
              title={title}
              rows={rows}
              totalRows={totalRows}
              downloadFilename={resolvedDownloadFilename}
              fetchAllRowsForExport={fetchAllRowsForExport}
              normalizeFinance
            />
          )}
          {totalPages > 1 && (
            <div className="mt-3 flex items-center justify-between text-xs text-quick-gray-light">
              <span>
                Page {page} of {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => loadPage(page - 1, new AbortController().signal)}
                  className="rounded border border-white/10 px-2 py-1 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages || loading}
                  onClick={() => loadPage(page + 1, new AbortController().signal)}
                  className="rounded border border-white/10 px-2 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );

  if (fixed) {
    return tableContent;
  }

  return (
    <div className="glass-card mb-3 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-left transition hover:bg-white/5"
      >
        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          <p className="text-xs text-quick-gray-light">{totalRows.toLocaleString()} rows</p>
        </div>
        {open ? (
          <ChevronUp className="h-5 w-5 text-quick-gray-light" />
        ) : (
          <ChevronDown className="h-5 w-5 text-quick-gray-light" />
        )}
      </button>

      {open && tableContent}
    </div>
  );
}
