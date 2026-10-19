import type { ColDef, RowClassParams } from "ag-grid-community";
import {
  complianceCellTone,
  growthCellTone,
  isComplianceForecastColumn,
  isGrowthColumn,
  isLabelColumn,
  type FinanceCellTone,
} from "@/lib/financeTableFormat";

export const financeDefaultColDef: ColDef = {
  sortable: true,
  filter: true,
  resizable: true,
  flex: 1,
  minWidth: 110,
};

function toneToCellClass(tone: FinanceCellTone | null): string | undefined {
  if (!tone) return undefined;
  if (tone === "pos") return "ops-grid-cell-priority-green";
  if (tone === "neg") return "ops-grid-cell-danger";
  return "ops-grid-cell-priority-yellow";
}

function resolveCellClass(
  column: string,
  columns: string[],
  value: unknown,
  isTotal: boolean,
): string | undefined {
  if (isTotal) return undefined;
  if (isGrowthColumn(column)) return toneToCellClass(growthCellTone(value));
  if (isComplianceForecastColumn(column)) {
    return toneToCellClass(complianceCellTone(String(value ?? ""), column));
  }
  return undefined;
}

export function isFinanceTotalRow(
  row: Record<string, unknown>,
  columns: string[],
): boolean {
  if (!columns.length) return false;
  const first = String(row[columns[0]] ?? "").trim().toUpperCase();
  if (first === "TOTAL") return true;
  return columns.some((col) => String(row[col] ?? "").trim().toUpperCase() === "TOTAL");
}

export function buildFinanceColumnDefs(
  columns: string[],
): ColDef<Record<string, unknown>>[] {
  return columns.map((column) => {
    const isLabel = isLabelColumn(column, columns);
    const colDef: ColDef<Record<string, unknown>> = {
      field: column,
      headerName: column.toUpperCase(),
      minWidth: isLabel ? 130 : 110,
      filter: "agTextColumnFilter",
      cellClass: (params) => {
        const classes: string[] = [];
        if (!isLabel) classes.push("finance-cell-right");
        const highlight = resolveCellClass(
          column,
          columns,
          params.value,
          isFinanceTotalRow(params.data ?? {}, columns),
        );
        if (highlight) classes.push(highlight);
        if (
          column.trim().toUpperCase() === "SKU" &&
          Boolean(params.data?.highlightMissingPalletSizes)
        ) {
          classes.push("ops-grid-cell-danger");
        }
        if (
          column.trim().toUpperCase() === "AMOUNT" &&
          Boolean(params.data?.highlightNegativeAmount)
        ) {
          classes.push("ops-grid-cell-danger");
        }
        const parcelField = column.trim().toUpperCase();
        if (
          (parcelField === "NUMBEROFPARCELS" || parcelField === "ORDER") &&
          Boolean(params.data?.highlightMissingParcels)
        ) {
          classes.push("ops-grid-cell-danger");
        }
        return classes.length ? classes : undefined;
      },
    };
    if (!isLabel) {
      colDef.type = "rightAligned";
    }
    return colDef;
  });
}

export function financeRowClassRules(columns: string[]) {
  return {
    "finance-total-row": (params: RowClassParams<Record<string, unknown>>) =>
      params.data ? isFinanceTotalRow(params.data, columns) : false,
  };
}
