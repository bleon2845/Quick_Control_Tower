"use client";

import { memo, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import { AgGridReact } from "ag-grid-react";
import {
  AllCommunityModule,
  ModuleRegistry,
  type ColDef,
  type ICellRendererParams,
  type ValueFormatterParams,
} from "ag-grid-community";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { formatDecimal, formatNumber, formatPct } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialPipelineRow } from "@/types/commercial";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type Props = {
  rows: CommercialPipelineRow[];
};

function moneyFormatter(params: ValueFormatterParams<CommercialPipelineRow>): string {
  const v = Number(params.value ?? 0);
  if (Number.isNaN(v)) return "";
  return `$${formatNumber(Math.round(v))}`;
}

function rankCellClass(rank: number | null | undefined): string | undefined {
  const n = Number(rank ?? 0);
  if (!Number.isFinite(n) || n <= 0) return undefined;
  if (n === 1) return "ops-grid-cell-priority-green";
  if (n === 2) return "ops-grid-cell-priority-yellow";
  if (n === 3) return "ops-grid-cell-priority-orange";
  return "ops-grid-cell-priority-red";
}

function PctBarCell(params: ICellRendererParams<CommercialPipelineRow>) {
  const pct = Number(params.value ?? 0);
  const width = Math.max(0, Math.min(100, Number.isFinite(pct) ? pct : 0));
  return (
    <div className="flex h-full items-center gap-2">
      <div className="h-1.5 min-w-[48px] flex-1 overflow-hidden rounded-full bg-black/10">
        <div className="h-full rounded-full bg-[#A5A5A5]" style={{ width: `${width}%` }} />
      </div>
      <span className="shrink-0 text-[0.75rem] font-semibold text-[#111111]">{formatPct(pct)}</span>
    </div>
  );
}

function PipelineByCommercialTablePanelInner({ rows }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const columnDefs = useMemo<ColDef<CommercialPipelineRow>[]>(
    () => [
      {
        field: "rankCreated",
        headerName: t("commercial.pipeline.columns.rankCreated"),
        minWidth: 110,
        maxWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
        cellClass: (p) => rankCellClass(p.value as number),
        sort: "asc",
      },
      {
        field: "rankWon",
        headerName: t("commercial.pipeline.columns.rankWon"),
        minWidth: 110,
        maxWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
        cellClass: (p) => rankCellClass(p.value as number),
      },
      {
        field: "ownerName",
        headerName: t("commercial.pipeline.columns.commercial"),
        flex: 1.2,
        minWidth: 140,
        filter: "agTextColumnFilter",
      },
      {
        field: "totalDeals",
        headerName: t("commercial.pipeline.columns.totalDeals"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "totalAmount",
        headerName: t("commercial.pipeline.columns.totalAmount"),
        minWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: moneyFormatter,
      },
      {
        field: "wonDeals",
        headerName: t("commercial.pipeline.columns.wonDeals"),
        minWidth: 110,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueGetter: (p) => p.data?.wonDeals ?? p.data?.closedDeals ?? 0,
        valueFormatter: (p) => formatNumber(Number(p.value ?? 0)),
      },
      {
        field: "wonAmount",
        headerName: t("commercial.pipeline.columns.wonAmount"),
        minWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueGetter: (p) => p.data?.wonAmount ?? p.data?.closedAmount ?? 0,
        valueFormatter: moneyFormatter,
      },
      {
        field: "conversionPct",
        headerName: t("commercial.pipeline.columns.pctAmount"),
        minWidth: 140,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        cellRenderer: PctBarCell,
      },
      {
        field: "dealsConversionPct",
        headerName: t("commercial.pipeline.columns.pctDeals"),
        minWidth: 140,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueGetter: (p) => {
          if (p.data?.dealsConversionPct != null) return p.data.dealsConversionPct;
          const total = Number(p.data?.totalDeals ?? 0);
          const won = Number(p.data?.wonDeals ?? p.data?.closedDeals ?? 0);
          return total > 0 ? Math.round((won / total) * 1000) / 10 : 0;
        },
        cellRenderer: PctBarCell,
      },
      {
        field: "avgDaysWon",
        headerName: t("commercial.pipeline.columns.avgDaysWon"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: (p) =>
          p.value == null || Number.isNaN(Number(p.value))
            ? "—"
            : formatDecimal(Number(p.value), 1),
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
      t("commercial.pipeline.columns.rankCreated"),
      t("commercial.pipeline.columns.rankWon"),
      t("commercial.pipeline.columns.commercial"),
      t("commercial.pipeline.columns.totalDeals"),
      t("commercial.pipeline.columns.totalAmount"),
      t("commercial.pipeline.columns.wonDeals"),
      t("commercial.pipeline.columns.wonAmount"),
      t("commercial.pipeline.columns.pctAmount"),
      t("commercial.pipeline.columns.pctDeals"),
      t("commercial.pipeline.columns.avgDaysWon"),
    ],
    [t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((r) => {
        const total = Number(r.totalDeals ?? 0);
        const won = Number(r.wonDeals ?? r.closedDeals ?? 0);
        const pctDeals =
          r.dealsConversionPct != null
            ? r.dealsConversionPct
            : total > 0
              ? Math.round((won / total) * 1000) / 10
              : 0;
        return {
          [exportColumns[0]]: r.rankCreated,
          [exportColumns[1]]: r.rankWon,
          [exportColumns[2]]: r.ownerName,
          [exportColumns[3]]: r.totalDeals,
          [exportColumns[4]]: r.totalAmount,
          [exportColumns[5]]: won,
          [exportColumns[6]]: r.wonAmount ?? r.closedAmount,
          [exportColumns[7]]: r.conversionPct,
          [exportColumns[8]]: pctDeals,
          [exportColumns[9]]: r.avgDaysWon ?? "",
        };
      }),
    [exportColumns, rows],
  );

  if (!rows.length) return null;

  return (
    <div className="ops-table-panel mb-6 overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80 shadow-lg shadow-black/30 backdrop-blur-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {t("commercial.pipeline.tableTitle")}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {rows.length.toLocaleString()} {t("commercial.tableRows")}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            totalRows={rows.length}
            downloadFilename="commercial-pipeline-by-commercial.csv"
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
              <AgGridReact<CommercialPipelineRow>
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
                getRowId={(p) => p.data.ownerName}
                overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("commercial.noTableData")}</span>`}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

const PipelineByCommercialTablePanel = memo(PipelineByCommercialTablePanelInner);
export default PipelineByCommercialTablePanel;
