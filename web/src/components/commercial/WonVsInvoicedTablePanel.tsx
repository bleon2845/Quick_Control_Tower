"use client";

import { memo, useMemo, useState } from "react";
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
import type { CommercialWonVsInvoicedRow } from "@/types/commercial";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/components/operational-overview/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type Props = {
  rows: CommercialWonVsInvoicedRow[];
};

function moneyFormatter(params: ValueFormatterParams<CommercialWonVsInvoicedRow>): string {
  const v = Number(params.value ?? 0);
  if (Number.isNaN(v)) return "";
  return `$${formatNumber(Math.round(v))}`;
}

function pctFormatter(params: ValueFormatterParams<CommercialWonVsInvoicedRow>): string {
  if (params.value == null || Number.isNaN(Number(params.value))) return "—";
  return `${Number(params.value).toFixed(1)}%`;
}

function periodFormatter(params: ValueFormatterParams<CommercialWonVsInvoicedRow>): string {
  const data = params.data;
  if (!data) return "";
  return `${String(data.dealMonth).padStart(2, "0")}/${data.dealYear}`;
}

function WonVsInvoicedTablePanelInner({ rows }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const columnDefs = useMemo<ColDef<CommercialWonVsInvoicedRow>[]>(
    () => [
      {
        field: "dealMonth",
        headerName: t("commercial.wonVsInvoiced.columns.period"),
        minWidth: 110,
        valueFormatter: periodFormatter,
        filter: "agTextColumnFilter",
      },
      {
        field: "clientName",
        headerName: t("commercial.wonVsInvoiced.columns.client"),
        flex: 1.4,
        minWidth: 160,
        filter: "agTextColumnFilter",
      },
      {
        field: "commercial",
        headerName: t("commercial.wonVsInvoiced.columns.commercial"),
        flex: 1,
        minWidth: 130,
        filter: "agTextColumnFilter",
      },
      {
        field: "crmAmount",
        headerName: t("commercial.wonVsInvoiced.columns.crmAmount"),
        minWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: moneyFormatter,
      },
      {
        field: "invoicedAmount",
        headerName: t("commercial.wonVsInvoiced.columns.invoicedAmount"),
        minWidth: 130,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: moneyFormatter,
        cellClass: (params) =>
          params.data?.highlightNotInvoiced ? "ops-grid-cell-danger" : undefined,
      },
      {
        field: "pctVsProjected",
        headerName: t("commercial.wonVsInvoiced.columns.pctVsProjected"),
        minWidth: 120,
        type: "numericColumn",
        filter: "agNumberColumnFilter",
        valueFormatter: pctFormatter,
        cellClass: (params) =>
          params.data?.highlightNotInvoiced ? "ops-grid-cell-danger" : undefined,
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
      t("commercial.wonVsInvoiced.columns.period"),
      t("commercial.wonVsInvoiced.columns.client"),
      t("commercial.wonVsInvoiced.columns.commercial"),
      t("commercial.wonVsInvoiced.columns.crmAmount"),
      t("commercial.wonVsInvoiced.columns.invoicedAmount"),
      t("commercial.wonVsInvoiced.columns.pctVsProjected"),
    ],
    [t],
  );

  const exportRows = useMemo(
    () =>
      rows.map((r) => ({
        [exportColumns[0]]: `${String(r.dealMonth).padStart(2, "0")}/${r.dealYear}`,
        [exportColumns[1]]: r.clientName,
        [exportColumns[2]]: r.commercial,
        [exportColumns[3]]: r.crmAmount,
        [exportColumns[4]]: r.invoicedAmount,
        [exportColumns[5]]: r.pctVsProjected ?? "",
      })),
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
              {t("commercial.wonVsInvoiced.title")}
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
            downloadFilename="commercial-won-vs-invoiced.csv"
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
          <div className="ops-overview-grid-scroll">
            <div className="ag-theme-alpine ops-overview-grid w-full">
              <AgGridReact<CommercialWonVsInvoicedRow>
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
                getRowId={(p) =>
                  `${p.data.dealYear}-${p.data.dealMonth}-${p.data.clientName}-${p.data.commercial}-${p.data.crmAmount}`
                }
                overlayNoRowsTemplate={`<span class="ops-grid-empty">${t("commercial.noTableData")}</span>`}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

const WonVsInvoicedTablePanel = memo(WonVsInvoicedTablePanelInner);
export default WonVsInvoicedTablePanel;
