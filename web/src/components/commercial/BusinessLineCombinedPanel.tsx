"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import CommercialDataTable from "@/components/commercial/CommercialDataTable";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialFilterState, CommercialTablePage } from "@/types/commercial";

type Props = {
  filters: CommercialFilterState;
  openTotalRows: number;
  closedTotalRows: number;
  fetchPage: (
    filters: CommercialFilterState,
    table: "business_line_open" | "business_line_closed",
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<CommercialTablePage>;
};

const PAGE_SIZE = 200;

export default function BusinessLineCombinedPanel({
  filters,
  openTotalRows,
  closedTotalRows,
  fetchPage,
}: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openRows, setOpenRows] = useState<Record<string, unknown>[]>([]);
  const [closedRows, setClosedRows] = useState<Record<string, unknown>[]>([]);

  const totalRows = openTotalRows + closedTotalRows;

  const load = useCallback(
    async (signal: AbortSignal) => {
      if (totalRows <= 0) {
        setOpenRows([]);
        setClosedRows([]);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const [openRes, closedRes] = await Promise.all([
          openTotalRows > 0
            ? fetchPage(filters, "business_line_open", 1, Math.min(PAGE_SIZE, Math.max(openTotalRows, 1)), signal)
            : Promise.resolve({ rows: [] as Record<string, string>[], totalRows: 0 }),
          closedTotalRows > 0
            ? fetchPage(
                filters,
                "business_line_closed",
                1,
                Math.min(PAGE_SIZE, Math.max(closedTotalRows, 1)),
                signal,
              )
            : Promise.resolve({ rows: [] as Record<string, string>[], totalRows: 0 }),
        ]);
        setOpenRows(openRes.rows as Record<string, unknown>[]);
        setClosedRows(closedRes.rows as Record<string, unknown>[]);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : t("commercial.failedToLoadTable"));
        setOpenRows([]);
        setClosedRows([]);
      } finally {
        setLoading(false);
      }
    },
    [closedTotalRows, fetchPage, filters, openTotalRows, t, totalRows],
  );

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [open, load]);

  if (totalRows <= 0) return null;

  return (
    <div className="ops-table-panel mb-6 overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80 shadow-lg shadow-black/30 backdrop-blur-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {t("commercial.businessLineCombined")}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {totalRows.toLocaleString()} {t("commercial.tableRows")}
              {loading ? "…" : ""}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
          aria-expanded={open}
        >
          {open ? (
            <>
              <ChevronUp className="h-4 w-4" aria-hidden />
              {t("commercial.hideTable")}
            </>
          ) : (
            <>
              <ChevronDown className="h-4 w-4" aria-hidden />
              {t("commercial.showTable")}
            </>
          )}
        </button>
      </div>

      {open ? (
        <div className="space-y-6 px-3 py-4 sm:px-4">
          {error ? <p className="text-sm text-red-300">{error}</p> : null}
          {openRows.length > 0 ? (
            <div>
              <p className="mb-2 font-display text-xs font-bold uppercase tracking-wide text-quick-yellow">
                {t("commercial.businessLineOpenSection")}
              </p>
              <CommercialDataTable
                title={t("commercial.businessLineOpen")}
                rows={openRows}
                totalRows={openTotalRows}
                heatmap
                downloadFilename="commercial-business-line-open.csv"
              />
            </div>
          ) : null}
          {closedRows.length > 0 ? (
            <div>
              <p className="mb-2 font-display text-xs font-bold uppercase tracking-wide text-quick-yellow">
                {t("commercial.businessLineClosedSection")}
              </p>
              <CommercialDataTable
                title={t("commercial.businessLineClosed")}
                rows={closedRows}
                totalRows={closedTotalRows}
                heatmap
                downloadFilename="commercial-business-line-closed.csv"
              />
            </div>
          ) : null}
          {!loading && !error && openRows.length === 0 && closedRows.length === 0 ? (
            <p className="py-6 text-center text-sm text-quick-gray-light">{t("commercial.noTableData")}</p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
