"use client";

import { memo, useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import { AgGridReact } from "ag-grid-react";
import {
  AllCommunityModule,
  ModuleRegistry,
  type ColDef,
  type ValueFormatterParams,
} from "ag-grid-community";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

export type KpiGridRecord = Record<string, unknown> & { __rowId: string };

export type KpiGridPage = {
  rows: Record<string, unknown>[];
  totalPages?: number;
  page?: number;
};

type Props = {
  title: string;
  downloadFilename: string;
  totalRows: number;
  fetchAll?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  fetchPage?: (page: number, pageSize: number, signal: AbortSignal) => Promise<KpiGridPage>;
  fetchAllForExport?: (signal: AbortSignal) => Promise<Record<string, unknown>[]>;
  pageSize?: number;
  reloadKey?: string;
  columnDefs?: ColDef<KpiGridRecord>[];
  getRowId?: (row: Record<string, unknown>, index: number) => string;
  exportColumns?: string[];
  mapExportRow?: (row: KpiGridRecord) => Record<string, unknown>;
};

const DEFAULT_PAGE_SIZE = 100;

function formatCell(params: ValueFormatterParams<KpiGridRecord>): string {
  const value = params.value;
  if (value == null || value === "") return "";
  if (typeof value === "number" && Number.isFinite(value)) return formatNumber(value);
  return String(value);
}

function defaultRowId(row: Record<string, unknown>, index: number): string {
  const order = row.ORDERNUMBER ?? row.orderNumber ?? row.order;
  const sku = row.SKU ?? row.sku;
  if (order && sku) return `${String(order)}::${String(sku)}::${index}`;
  if (order) return `${String(order)}::${index}`;
  return `row-${index}`;
}

function withRowIds(
  rows: Record<string, unknown>[],
  getRowId: Props["getRowId"],
  page: number,
): KpiGridRecord[] {
  return rows.map((row, index) => ({
    ...row,
    __rowId: `${page}-${getRowId?.(row, index) ?? defaultRowId(row, index)}`,
  }));
}

function deriveColumnDefs(rows: KpiGridRecord[]): ColDef<KpiGridRecord>[] {
  const keys = rows[0] ? Object.keys(rows[0]).filter((key) => key !== "__rowId") : [];
  return keys.map((field) => {
    const numeric = rows.some((row) => typeof row[field] === "number");
    return {
      field,
      headerName: field.replace(/_/g, " ").toUpperCase(),
      flex: 1,
      minWidth: 120,
      filter: numeric ? "agNumberColumnFilter" : "agTextColumnFilter",
      type: numeric ? "numericColumn" : undefined,
      valueFormatter: formatCell,
    };
  });
}

function KpiAgGridTablePanelInner({
  title,
  downloadFilename,
  totalRows,
  fetchAll,
  fetchPage,
  fetchAllForExport,
  pageSize = DEFAULT_PAGE_SIZE,
  reloadKey = "",
  columnDefs: columnDefsProp,
  getRowId,
  exportColumns: exportColumnsProp,
  mapExportRow,
}: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<KpiGridRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestIdRef = useRef(0);
  const paginated = Boolean(fetchPage);
  const fetchPageRef = useRef(fetchPage);
  const fetchAllRef = useRef(fetchAll);
  const getRowIdRef = useRef(getRowId);
  fetchPageRef.current = fetchPage;
  fetchAllRef.current = fetchAll;
  getRowIdRef.current = getRowId;

  useEffect(() => {
    if (!open || totalRows <= 0) return;
    const controller = new AbortController();
    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    setLoading(true);
    setError(null);

    const run = async () => {
      try {
        const pageFn = fetchPageRef.current;
        const allFn = fetchAllRef.current;
        if (pageFn) {
          const res = await pageFn(page, pageSize, controller.signal);
          if (controller.signal.aborted || requestId !== requestIdRef.current) return;
          setRows(withRowIds(res.rows, getRowIdRef.current, res.page ?? page));
          setTotalPages(Math.max(1, res.totalPages ?? Math.ceil(totalRows / pageSize)));
        } else if (allFn) {
          const collected = await allFn(controller.signal);
          if (controller.signal.aborted || requestId !== requestIdRef.current) return;
          setRows(withRowIds(collected, getRowIdRef.current, 1));
          setTotalPages(1);
        }
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        if (requestId !== requestIdRef.current) return;
        setRows([]);
        setError(e instanceof Error ? e.message : t("kpi.outbound.tableLoadError"));
      } finally {
        if (requestId === requestIdRef.current) setLoading(false);
      }
    };

    void run();
    return () => {
      requestIdRef.current += 1;
      controller.abort();
    };
  }, [open, page, pageSize, reloadKey, t, totalRows]);

  const columnDefs = useMemo<ColDef<KpiGridRecord>[]>(
    () => columnDefsProp ?? deriveColumnDefs(rows),
    [columnDefsProp, rows],
  );

  const defaultColDef = useMemo<ColDef>(
    () => ({
      sortable: true,
      filter: true,
      resizable: true,
      flex: 1,
      minWidth: 120,
    }),
    [],
  );

  const exportColumns = useMemo(() => {
    if (exportColumnsProp?.length) return exportColumnsProp;
    return columnDefs
      .map((col) => String(col.headerName || col.field || ""))
      .filter(Boolean);
  }, [columnDefs, exportColumnsProp]);

  const exportRows = useMemo(() => {
    if (mapExportRow) return rows.map(mapExportRow);
    const fields = columnDefs
      .map((col) => String(col.field || ""))
      .filter((field) => field && field !== "__rowId");
    return rows.map((row) => {
      const out: Record<string, unknown> = {};
      fields.forEach((field, index) => {
        out[exportColumns[index] ?? field] = row[field] ?? "";
      });
      return out;
    });
  }, [columnDefs, exportColumns, mapExportRow, rows]);

  if (totalRows <= 0) return null;

  const showGrid = columnDefs.length > 0 && rows.length > 0;

  return (
    <div className="ops-table-panel relative z-10 mb-6 mt-6 overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80 shadow-lg shadow-black/30 backdrop-blur-sm">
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
              {totalRows.toLocaleString()} {t("kpi.outbound.tableRows")}
              {loading ? "…" : ""}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            totalRows={totalRows}
            downloadFilename={downloadFilename}
            fetchAllRows={fetchAllForExport ?? fetchAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => {
              setOpen((value) => {
                const next = !value;
                if (next) setPage(1);
                return next;
              });
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
            aria-expanded={open}
          >
            {open ? (
              <>
                <ChevronUp className="h-4 w-4" aria-hidden />
                {t("kpi.outbound.hideTable")}
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4" aria-hidden />
                {t("kpi.outbound.showTable")}
              </>
            )}
          </button>
        </div>
      </div>

      {open ? (
        <div className="ops-table-panel-body relative z-10 px-3 py-3 sm:px-4 sm:py-4">
          {error ? <p className="mb-3 text-sm text-red-400">{error}</p> : null}
          {loading && !showGrid ? (
            <div className="flex h-24 items-center justify-center">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
            </div>
          ) : null}
          {!loading && !error && rows.length === 0 ? (
            <p className="px-2 py-8 text-center text-sm text-quick-gray-light">
              {t("kpi.outbound.noTableData")}
            </p>
          ) : null}
          {showGrid ? (
            <div className="ops-overview-grid-scroll h-[360px] overflow-auto">
              <div className="ag-theme-alpine ops-overview-grid h-full w-full">
                <AgGridReact<KpiGridRecord>
                  theme="legacy"
                  rowData={rows}
                  columnDefs={columnDefs}
                  defaultColDef={defaultColDef}
                  animateRows
                  suppressCellFocus
                  suppressDragLeaveHidesColumns
                  domLayout="normal"
                  headerHeight={44}
                  rowHeight={38}
                  getRowId={(params) => params.data.__rowId}
                  overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("kpi.outbound.noTableData")}</span>`}
                />
              </div>
            </div>
          ) : null}
          {paginated && totalPages > 1 ? (
            <div className="mt-3 flex items-center justify-between text-sm text-quick-gray-light">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((current) => Math.max(1, current - 1))}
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
                onClick={() => setPage((current) => current + 1)}
                className="rounded-lg border border-white/10 px-3 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

const KpiAgGridTablePanel = memo(KpiAgGridTablePanelInner);
export default KpiAgGridTablePanel;
