"use client";

import { memo, useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import { AllCommunityModule, ModuleRegistry, type ColDef, type RowClassParams } from "ag-grid-community";
import {
  complianceCellTone,
  isComplianceForecastColumn,
  isGrowthColumn,
  isLabelColumn,
  type FinanceCellTone,
} from "@/lib/financeTableFormat";
import type { TransportVariationStatus } from "@/types/brokerage";

import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import "@/shared/ui/operational-overview-grid.css";

ModuleRegistry.registerModules([AllCommunityModule]);

type TransportGridProps = {
  rows: Record<string, unknown>[];
  columns: string[];
  growthStatus?: Array<Record<string, TransportVariationStatus | null>>;
  emptyLabel?: string;
  onRowClicked?: (row: Record<string, unknown>) => void;
  selectedKey?: string;
};

function toneClass(tone: FinanceCellTone | null): string | undefined {
  if (!tone) return undefined;
  if (tone === "pos") return "ops-grid-cell-priority-green";
  if (tone === "neg") return "ops-grid-cell-danger";
  return "ops-grid-cell-priority-yellow";
}

function isTotalRow(row: Record<string, unknown>, columns: string[]): boolean {
  if (!columns.length) return false;
  const first = String(row[columns[0]] ?? "").trim().toUpperCase();
  if (first === "TOTAL") return true;
  return columns.some((column) => String(row[column] ?? "").trim().toUpperCase() === "TOTAL");
}

function growthToneClass(status: string | null | undefined): string | undefined {
  if (status === "positive") return "ops-grid-cell-priority-green";
  if (status === "negative") return "ops-grid-cell-danger";
  if (status === "neutral") return "ops-grid-cell-growth-neutral";
  return undefined;
}

function buildColumnDefs(
  columns: string[],
  rows: Record<string, unknown>[],
  growthStatus: Array<Record<string, TransportVariationStatus | null>> | undefined,
): ColDef<Record<string, unknown>>[] {
  return columns.map((column) => {
    const label = isLabelColumn(column, columns);
    const colDef: ColDef<Record<string, unknown>> = {
      field: column,
      headerName: column.toUpperCase(),
      minWidth: label ? 130 : 110,
      filter: "agTextColumnFilter",
      cellClass: (params) => {
        const classes: string[] = [];
        if (!label) classes.push("ag-right-aligned-cell");
        if (!isTotalRow(params.data ?? {}, columns)) {
          const rowIndex = params.data ? rows.indexOf(params.data) : -1;
          const status = rowIndex >= 0 ? growthStatus?.[rowIndex]?.[column] : undefined;
          const tone = isGrowthColumn(column)
            ? null
            : isComplianceForecastColumn(column)
              ? complianceCellTone(String(params.value ?? ""), column)
              : null;
          const highlight = isGrowthColumn(column) ? growthToneClass(status) : toneClass(tone);
          if (highlight) classes.push(highlight);
        }
        return classes.length ? classes : undefined;
      },
    };
    if (!label) colDef.type = "rightAligned";
    return colDef;
  });
}

function TransportGridInner({
  rows,
  columns,
  growthStatus,
  emptyLabel = "No data available.",
  onRowClicked,
  selectedKey,
}: TransportGridProps) {
  const columnDefs = useMemo(() => buildColumnDefs(columns, rows, growthStatus), [columns, rows, growthStatus]);
  const rowClassRules = useMemo(
    () => ({
      "finance-total-row": (params: RowClassParams<Record<string, unknown>>) =>
        params.data ? isTotalRow(params.data, columns) : false,
      "transport-row-selected": (params: RowClassParams<Record<string, unknown>>) =>
        Boolean(selectedKey) && columns.map((column) => String(params.data?.[column] ?? "")).join("|") === selectedKey,
    }),
    [columns, selectedKey],
  );

  if (!columns.length) return null;

  return (
    <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-white">
      <div className="ops-overview-grid-scroll">
        <div className="ag-theme-alpine ops-overview-grid transport-cabina-grid w-full">
          <AgGridReact<Record<string, unknown>>
            theme="legacy"
            rowData={rows}
            columnDefs={columnDefs}
            defaultColDef={{ sortable: true, filter: true, resizable: true, flex: 1, minWidth: 110 }}
            rowClassRules={rowClassRules}
            animateRows
            suppressCellFocus
            suppressDragLeaveHidesColumns
            suppressFieldDotNotation
            domLayout="autoHeight"
            headerHeight={44}
            rowHeight={38}
            getRowId={(params) => columns.map((column) => String(params.data?.[column] ?? "")).join("|")}
            overlayNoRowsTemplate={`<span class="ops-grid-empty">${emptyLabel}</span>`}
            onRowClicked={
              onRowClicked
                ? (event) => {
                    if (event.data) onRowClicked(event.data);
                  }
                : undefined
            }
          />
        </div>
      </div>
    </div>
  );
}

export default memo(TransportGridInner);
