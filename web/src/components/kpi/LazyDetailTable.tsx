"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import DataTable from "@/components/kpi/DataTable";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import type { KpiDetailPage, KpiFilterState } from "@/types/kpi";

type LazyDetailTableProps = {
  title: string;
  downloadFilename: string;
  totalRows: number;
  filters: KpiFilterState;
  fetchPage: (
    filters: KpiFilterState,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<KpiDetailPage>;
};

const PAGE_SIZE = 100;

export default function LazyDetailTable({
  title,
  downloadFilename,
  totalRows,
  filters,
  fetchPage,
}: LazyDetailTableProps) {
  const [open, setOpen] = useState(false);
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
        const res = await fetchPage(filters, targetPage, PAGE_SIZE, signal);
        setRows(res.rows);
        setTotalPages(res.totalPages);
        setPage(res.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Failed to load detail table");
      } finally {
        setLoading(false);
      }
    },
    [fetchPage, filters],
  );

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    loadPage(1, controller.signal);
    return () => controller.abort();
  }, [open, filters, loadPage]);

  const handleToggle = () => setOpen((v) => !v);

  const goToPage = (next: number) => {
    const controller = new AbortController();
    loadPage(next, controller.signal);
  };

  const fetchAllRowsForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        (page, pageSize, exportSignal) => fetchPage(filters, page, pageSize, exportSignal),
        signal,
      ),
    [fetchPage, filters, totalRows],
  );

  if (totalRows === 0) return null;

  return (
    <div className="glass-card overflow-hidden">
      <button
        type="button"
        onClick={handleToggle}
        className="flex w-full items-center justify-between px-4 py-3 text-left transition hover:bg-white/5"
      >
        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          <p className="text-xs text-quick-gray-light">
            {totalRows.toLocaleString()} rows — load on demand to improve performance
          </p>
        </div>
        {open ? (
          <ChevronUp className="h-5 w-5 text-quick-yellow" />
        ) : (
          <ChevronDown className="h-5 w-5 text-quick-gray-light" />
        )}
      </button>

      {open && (
        <div className="border-t border-white/5 p-4">
          {loading && (
            <div className="mb-3 flex h-16 items-center justify-center">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
            </div>
          )}
          {error && <p className="mb-3 text-sm text-red-400">{error}</p>}
          {!loading && rows.length > 0 && (
            <>
              <DataTable
                title={title}
                rows={rows}
                totalRows={totalRows}
                downloadFilename={downloadFilename}
                fetchAllRowsForExport={fetchAllRowsForExport}
                maxHeight={360}
              />
              {totalPages > 1 && (
                <div className="mt-3 flex items-center justify-between text-sm text-quick-gray-light">
                  <button
                    type="button"
                    disabled={page <= 1 || loading}
                    onClick={() => goToPage(page - 1)}
                    className="rounded-lg border border-white/10 px-3 py-1 disabled:opacity-40"
                  >
                    Previous
                  </button>
                  <span>
                    Page {page} of {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={page >= totalPages || loading}
                    onClick={() => goToPage(page + 1)}
                    className="rounded-lg border border-white/10 px-3 py-1 disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
