"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import CommercialDataTable from "@/components/commercial/CommercialDataTable";
import DataTable from "@/components/kpi/DataTable";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialFilterState, CommercialTableKey, CommercialTablePage } from "@/types/commercial";

type Props = {
  title: string;
  totalRows: number;
  filters: CommercialFilterState;
  table: CommercialTableKey;
  downloadFilename?: string;
  fetchPage: (    filters: CommercialFilterState,
    table: CommercialTableKey,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<CommercialTablePage>;
};

const PAGE_SIZE = 100;

const HEATMAP_TABLES: CommercialTableKey[] = ["business_line_open", "business_line_closed"];

export default function LazyCommercialTable({
  title,
  totalRows,
  filters,
  table,
  downloadFilename,
  fetchPage,
}: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [heatmap, setHeatmap] = useState(false);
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
        setHeatmap(Boolean(res.heatmap));
        setTotalPages(Math.max(1, Math.ceil(res.totalRows / PAGE_SIZE)));
        setPage(res.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : t("commercial.failedToLoadTable"));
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

  return (
    <div className="ops-table-panel mb-3 overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-br from-quick-gray-dark/80 to-quick-black/90 backdrop-blur-sm">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3 text-left transition hover:bg-white/5"
      >
        <div>
          <h3 className="font-display text-sm font-bold uppercase text-white sm:text-base">{title}</h3>
          <p className="text-xs text-quick-gray-light">
            {totalRows.toLocaleString()} {t("commercial.tableRows")}
          </p>
        </div>
        {open ? (
          <ChevronUp className="h-5 w-5 text-quick-gray-light" />
        ) : (
          <ChevronDown className="h-5 w-5 text-quick-gray-light" />
        )}
      </button>

      {open && (
        <div className="border-t border-white/5 p-4">
          {loading && rows.length === 0 && (
            <div className="flex h-24 items-center justify-center">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
            </div>
          )}
          {error && <p className="text-sm text-red-300">{error}</p>}
          {rows.length > 0 && (
            <>
              {heatmap || HEATMAP_TABLES.includes(table) ? (
                <CommercialDataTable
                  title={title}
                  rows={rows}
                  totalRows={totalRows}
                  heatmap
                  downloadFilename={resolvedDownloadFilename}
                  fetchAllRowsForExport={fetchAllRowsForExport}
                />
              ) : (
                <DataTable
                  title={title}
                  rows={rows}
                  totalRows={totalRows}
                  downloadFilename={resolvedDownloadFilename}
                  fetchAllRowsForExport={fetchAllRowsForExport}
                />
              )}
              {totalPages > 1 && (
                <div className="mt-3 flex items-center justify-between text-xs text-quick-gray-light">
                  <span>
                    {t("commercial.pageOf")
                      .replace("{page}", String(page))
                      .replace("{total}", String(totalPages))}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={page <= 1 || loading}
                      onClick={() => loadPage(page - 1, new AbortController().signal)}
                      className="rounded border border-white/10 px-2 py-1 disabled:opacity-40"
                    >
                      {t("commercial.prev")}
                    </button>
                    <button
                      type="button"
                      disabled={page >= totalPages || loading}
                      onClick={() => loadPage(page + 1, new AbortController().signal)}
                      className="rounded border border-white/10 px-2 py-1 disabled:opacity-40"
                    >
                      {t("commercial.next")}
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
