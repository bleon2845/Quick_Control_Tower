"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import TableCsvExportButton from "@/shared/ui/table-csv-export-button";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { BlockSkeleton, ErrorState, EmptyState } from "@/shared/ui/state-message";
import type { FinanceComplianceStatus, FinanceFilterState, FinanceGrowthStatus, FinanceTableKey, FinanceTablePage } from "@/types/finance";
import { FinanceRowsTable } from "@/features/finance/components/FinanceRowsTable";

type LazyFinanceTableProps = {
  title: string;
  totalRows: number;
  filters: FinanceFilterState;
  table: FinanceTableKey;
  downloadFilename?: string;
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
const csvClass =
  "inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1";

export function LazyFinanceTable({
  title,
  totalRows,
  filters,
  table,
  downloadFilename,
  fixed = false,
  fetchPage,
}: LazyFinanceTableProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(fixed);
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [columns, setColumns] = useState<string[]>([]);
  const [growthStatus, setGrowthStatus] = useState<Array<Record<string, FinanceGrowthStatus | null>>>([]);
  const [complianceStatus, setComplianceStatus] = useState<Array<Record<string, FinanceComplianceStatus | null>>>([]);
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
        setGrowthStatus(res.growthStatus ?? []);
        setComplianceStatus(res.complianceStatus ?? []);
        setTotalPages(Math.max(1, Math.ceil(res.totalRows / PAGE_SIZE)));
        setPage(res.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : t("finance.board.tableError"));
      } finally {
        setLoading(false);
      }
    },
    [fetchPage, filters, table, t],
  );

  const fetchAllRowsForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        (exportPage, pageSize, exportSignal) => fetchPage(filters, table, exportPage, pageSize, exportSignal),
        signal,
      ),
    [fetchPage, filters, table, totalRows],
  );

  useEffect(() => {
    if (!open && !fixed) return;
    const controller = new AbortController();
    loadPage(1, controller.signal);
    return () => controller.abort();
  }, [open, fixed, filters, table, loadPage]);

  if (totalRows === 0) return null;

  const visible = open || fixed;

  return (
    <section className="mb-3 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3">
        <div>
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
          <p className="text-[12px] text-cabina-t2">{t("finance.board.rows").replace("{count}", totalRows.toLocaleString())}</p>
        </div>
        <div className="flex items-center gap-2">
          <TableCsvExportButton
            rows={rows}
            columns={columns}
            totalRows={totalRows}
            downloadFilename={downloadFilename ?? `${table}.csv`}
            fetchAllRows={fetchAllRowsForExport}
            normalizeFinance
            className={csvClass}
          />
          {!fixed ? (
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              className={`inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 ${cabinaFocus}`}
              aria-expanded={open}
            >
              {open ? <ChevronUp className="h-4 w-4" aria-hidden /> : <ChevronDown className="h-4 w-4" aria-hidden />}
              {open ? t("finance.board.hide") : t("finance.board.show")}
            </button>
          ) : null}
        </div>
      </header>
      {visible ? (
        <div className="p-3">
          {loading && rows.length === 0 ? <BlockSkeleton /> : null}
          {error ? (
            <ErrorState
              title={t("finance.board.tableErrorTitle")}
              detail={error}
              retryLabel={t("finance.board.retry")}
              onRetry={() => loadPage(page, new AbortController().signal)}
            />
          ) : null}
          {!loading && !error && rows.length === 0 ? (
            <EmptyState title={t("finance.board.tableEmptyTitle")} detail={t("finance.board.tableEmptyDetail")} />
          ) : null}
          {rows.length > 0 && columns.length > 0 ? (
            <>
              <FinanceRowsTable columns={columns} rows={rows} growthStatus={growthStatus} complianceStatus={complianceStatus} />
              {totalPages > 1 ? (
                <div className="mt-3 flex items-center justify-between gap-3 text-[13px] text-cabina-t2">
                  <span>{t("finance.board.page").replace("{page}", String(page)).replace("{pages}", String(totalPages))}</span>
                  <div className="flex gap-2">
                    <Button variant="secondary" disabled={page <= 1 || loading} onClick={() => loadPage(page - 1, new AbortController().signal)}>
                      {t("finance.board.prev")}
                    </Button>
                    <Button variant="secondary" disabled={page >= totalPages || loading} onClick={() => loadPage(page + 1, new AbortController().signal)}>
                      {t("finance.board.next")}
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
