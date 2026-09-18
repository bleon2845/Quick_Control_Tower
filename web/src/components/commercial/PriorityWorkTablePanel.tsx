"use client";

import { memo, useCallback, useEffect, useMemo, useState } from "react";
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
import type { CommercialFilterState, CommercialPriorityWorkRow } from "@/types/commercial";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

const PAGE_SIZE = 200;

type Props = {
  filters: CommercialFilterState;
  totalRows: number;
  fetchPage: (
    filters: CommercialFilterState,
    table: "priority_work",
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<{
    rows: Record<string, string>[];
    totalRows: number;
    page: number;
    pageSize: number;
  }>;
};

function moneyFormatter(params: ValueFormatterParams<CommercialPriorityWorkRow>): string {
  const v = Number(params.value ?? 0);
  if (Number.isNaN(v)) return "";
  return `$${formatNumber(Math.round(v))}`;
}

function pctFormatter(params: ValueFormatterParams<CommercialPriorityWorkRow>): string {
  if (params.value == null || params.value === "" || Number.isNaN(Number(params.value))) return "—";
  return `${Number(params.value).toFixed(0)}%`;
}

function probabilityTone(prob: number | null): CommercialPriorityWorkRow["probabilityTone"] {
  if (prob == null || Number.isNaN(prob)) return null;
  const rounded = Math.round(prob);
  if (rounded >= 90) return "green";
  if (rounded >= 75) return "yellow";
  if (rounded >= 50) return "red";
  return null;
}

function mapRow(raw: Record<string, string>, idx: number): CommercialPriorityWorkRow {
  const amount = Number(raw.Amount ?? raw.amount ?? 0);
  const days = Number(raw["Días abiertos"] ?? raw.days_open ?? 0);
  const probRaw = raw["Probability %"] ?? raw.probability_pct ?? "";
  const prob = probRaw === "" || probRaw == null ? null : Number(probRaw);
  const probabilityPct = prob != null && !Number.isNaN(prob) ? prob : null;
  const businessLine = String(
    raw["Business Line"] ?? raw["Línea de negocio"] ?? raw.business_line ?? "",
  );
  return {
    id: `${idx}-${raw.Account ?? raw.account_name ?? ""}-${businessLine}-${raw.Comercial ?? ""}`,
    account: String(raw.Account ?? raw.account_name ?? ""),
    commercial: String(raw.Comercial ?? raw.owner_name ?? ""),
    amount: Number.isNaN(amount) ? 0 : amount,
    businessLine,
    daysOpen: Number.isNaN(days) ? 0 : days,
    probabilityPct,
    stage: String(raw.Stage ?? raw.stage ?? ""),
    created: String(raw.Created ?? raw.created_time ?? ""),
    probabilityTone: probabilityTone(probabilityPct),
  };
}

function PriorityWorkTablePanelInner({ filters, totalRows, fetchPage }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<CommercialPriorityWorkRow[]>([]);
  const [loading, setLoading] = useState(false);

  const loadAll = useCallback(
    async (signal: AbortSignal) => {
      if (totalRows <= 0) {
        setRows([]);
        return;
      }
      setLoading(true);
      try {
        const pages = Math.max(1, Math.ceil(totalRows / PAGE_SIZE));
        const collected: CommercialPriorityWorkRow[] = [];
        for (let page = 1; page <= pages; page += 1) {
          const res = await fetchPage(filters, "priority_work", page, PAGE_SIZE, signal);
          collected.push(...res.rows.map((r, i) => mapRow(r, collected.length + i)));
          if (res.rows.length < PAGE_SIZE) break;
        }
        setRows(collected);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setRows([]);
      } finally {
        setLoading(false);
      }
    },
    [fetchPage, filters, totalRows],
  );

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [open, loadAll]);

  const columnDefs = useMemo<ColDef<CommercialPriorityWorkRow>[]>(
    () => [
      {
        field: "account",
        headerName: t("commercial.priorityWorkColumns.account"),
        flex: 1.2,
        minWidth: 140,
        filter: "agTextColumnFilter",
      },
      {
        field: "businessLine",
        headerName: t("commercial.priorityWorkColumns.businessLine"),
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "commercial",
        headerName: t("commercial.priorityWorkColumns.commercial"),
        flex: 1,
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "stage",
        headerName: t("commercial.priorityWorkColumns.stage"),
        minWidth: 120,
        filter: "agTextColumnFilter",
      },
      {
        field: "amount",
        headerName: t("commercial.priorityWorkColumns.amount"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: moneyFormatter,
      },
      {
        field: "daysOpen",
        headerName: t("commercial.priorityWorkColumns.daysOpen"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "probabilityPct",
        headerName: t("commercial.priorityWorkColumns.probability"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: pctFormatter,
        cellClass: (params) => {
          const tone = params.data?.probabilityTone;
          if (tone === "green") return "ops-grid-cell-priority-green";
          if (tone === "yellow") return "ops-grid-cell-priority-yellow";
          if (tone === "red") return "ops-grid-cell-priority-red";
          return undefined;
        },
      },
    ],
    [t],
  );

  const defaultColDef = useMemo<ColDef>(
    () => ({
      sortable: true,
      filter: true,
      resizable: true,
      flex: 1,
      minWidth: 110,
    }),
    [],
  );

  const exportColumns = useMemo(
    () => [
      t("commercial.priorityWorkColumns.account"),
      t("commercial.priorityWorkColumns.businessLine"),
      t("commercial.priorityWorkColumns.commercial"),
      t("commercial.priorityWorkColumns.stage"),
      t("commercial.priorityWorkColumns.amount"),
      t("commercial.priorityWorkColumns.daysOpen"),
      t("commercial.priorityWorkColumns.probability"),
    ],
    [t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((r) => ({
        [exportColumns[0]]: r.account,
        [exportColumns[1]]: r.businessLine,
        [exportColumns[2]]: r.commercial,
        [exportColumns[3]]: r.stage,
        [exportColumns[4]]: r.amount,
        [exportColumns[5]]: r.daysOpen,
        [exportColumns[6]]: r.probabilityPct ?? "",
      })),
    [exportColumns, rows],
  );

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
              {t("commercial.priorityWork")}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {totalRows.toLocaleString()} {t("commercial.tableRows")}
              {loading ? "…" : ""}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            totalRows={rows.length || totalRows}
            downloadFilename="commercial-priority-work.csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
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
      </div>

      {open ? (
        <div className="ops-table-panel-body px-3 py-3 sm:px-4 sm:py-4">
          <div className="ops-overview-grid-scroll max-h-[420px] overflow-auto">
            <div className="ag-theme-alpine ops-overview-grid w-full">
              <AgGridReact<CommercialPriorityWorkRow>
                theme="legacy"
                rowData={rows}
                columnDefs={columnDefs}
                defaultColDef={defaultColDef}
                animateRows
                suppressCellFocus
                suppressDragLeaveHidesColumns
                domLayout="autoHeight"
                headerHeight={44}
                rowHeight={38}
                getRowId={(p) => p.data.id}
                overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("commercial.noTableData")}</span>`}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

const PriorityWorkTablePanel = memo(PriorityWorkTablePanelInner);
export default PriorityWorkTablePanel;
