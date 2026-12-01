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
import TableCsvExportButton from "@/features/customer-kpi/components/TableCsvExportButton";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/features/customer-kpi/kpi-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

export type KpiGridRecord = Record<string, unknown> & { __rowId: string };

export type KpiGridPage = {
  rows: Record<string, unknown>[];
  totalPages?: number;
  page?: number;
  totalRows?: number;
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
  defaultOpen?: boolean;
  hideWhenEmpty?: boolean;
  onRowClicked?: (row: KpiGridRecord) => void;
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
      cellClass: numeric ? undefined : /order|sku|asn|client/i.test(field) ? "kpi-cell-mono" : undefined,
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
  defaultOpen = false,
  hideWhenEmpty = true,
  onRowClicked,
}: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(defaultOpen);
  const [rows, setRows] = useState<KpiGridRecord[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loadedTotal, setLoadedTotal] = useState(totalRows);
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
    setPage(1);
  }, [reloadKey]);

  useEffect(() => {
    if (!open) return;
    if (hideWhenEmpty && totalRows <= 0) return;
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
          if (typeof res.totalRows === "number") setLoadedTotal(res.totalRows);
          setTotalPages(Math.max(1, res.totalPages ?? Math.ceil((res.totalRows ?? totalRows) / pageSize)));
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
  }, [hideWhenEmpty, open, page, pageSize, reloadKey, t]);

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

  if (hideWhenEmpty && totalRows <= 0) return null;

  const showGrid = columnDefs.length > 0 && rows.length > 0;

  return (
    <div className="relative z-10 mb-6 mt-6 overflow-hidden rounded-[6px] border border-cabina-b1 bg-cabina-s1">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[6px] bg-cabina-s2 text-cabina-t2">
            <Table2 className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate text-[13px] font-semibold text-cabina-t1">
              {title}
            </h3>
            <p className="text-xs text-cabina-t3">
              {(loadedTotal || totalRows).toLocaleString()} {t("kpi.outbound.tableRows")}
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
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-semibold text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1 disabled:cursor-not-allowed disabled:opacity-50"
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
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-semibold text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1"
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
        <div className="relative z-10 px-3 py-3 sm:px-4 sm:py-4">
          {error ? <p className="mb-3 text-sm text-cabina-neg">{error}</p> : null}
          {loading && !showGrid ? (
            <div className="flex h-24 items-center justify-center">
              <div className="h-6 w-6 animate-spin rounded-full border-2 border-cabina-t1 border-t-transparent" />
            </div>
          ) : null}
          {!loading && !error && rows.length === 0 ? (
            <p className="px-2 py-8 text-center text-sm text-cabina-t2">
              {t("kpi.outbound.noTableData")}
            </p>
          ) : null}
          {showGrid ? (
            <div className="kpi-cabina-scroll h-[360px] overflow-auto rounded-lg border border-cabina-b1">
              <div className="ag-theme-alpine kpi-cabina-grid h-full w-full">
                <AgGridReact<KpiGridRecord>
                  theme="legacy"
                  rowData={rows}
                  columnDefs={columnDefs}
                  defaultColDef={defaultColDef}
                  animateRows
                  suppressCellFocus
                  suppressDragLeaveHidesColumns
                  domLayout="normal"
                  headerHeight={36}
                  rowHeight={44}
                  getRowId={(params) => params.data.__rowId}
                  overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("kpi.outbound.noTableData")}</span>`}
                  getRowClass={() => (onRowClicked ? "cursor-pointer" : "")}
                  onRowClicked={(event) => {
                    if (event.data) onRowClicked?.(event.data);
                  }}
                />
              </div>
            </div>
          ) : null}
          {paginated && totalPages > 1 ? (
            <div className="mt-3 flex items-center justify-between text-sm text-cabina-t2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                className="rounded-lg border border-cabina-b1 px-3 py-1 disabled:opacity-40"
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
                className="rounded-lg border border-cabina-b1 px-3 py-1 disabled:opacity-40"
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
