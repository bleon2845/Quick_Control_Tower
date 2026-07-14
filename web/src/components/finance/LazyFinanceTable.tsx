"use client";

import { useCallback, useEffect, useState } from "react";
import FinanceGrid from "@/components/finance/FinanceGrid";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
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
  const [columns, setColumns] = useState<string[]>([]);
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
        setColumns(res.columns ?? (res.rows[0] ? Object.keys(res.rows[0]) : []));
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
        (exportPage, pageSize, exportSignal) =>
          fetchPage(filters, table, exportPage, pageSize, exportSignal),
        signal,
      ),
    [fetchPage, filters, table, totalRows],
  );

  const resolvedDownloadFilename = downloadFilename ?? `${table}.csv`;

  useEffect(() => {
    if (!open && !fixed) return;
    const controller = new AbortController();
    loadPage(1, controller.signal);
    return () => controller.abort();
  }, [open, fixed, filters, table, loadPage]);

  if (totalRows === 0) return null;

  return (
    <FinanceTablePanel
      title={title}
      totalRows={totalRows}
      rows={rows}
      columns={columns}
      downloadFilename={resolvedDownloadFilename}
      fetchAllRowsForExport={fetchAllRowsForExport}
      normalizeFinance
      open={open}
      onToggle={() => setOpen((v) => !v)}
      fixed={fixed}
      loading={loading}
      error={error}
    >
      {rows.length > 0 && columns.length > 0 && (
        <>
          <FinanceGrid rows={rows} columns={columns} />
          {totalPages > 1 && (
            <div className="finance-grid-pagination">
              <span>
                Page {page} of {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => loadPage(page - 1, new AbortController().signal)}
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages || loading}
                  onClick={() => loadPage(page + 1, new AbortController().signal)}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </FinanceTablePanel>
  );
}
