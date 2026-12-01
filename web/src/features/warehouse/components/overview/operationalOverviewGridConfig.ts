import type { ColDef, ColumnState } from "ag-grid-community";
import { formatNumber } from "@/lib/kpiFormat";
import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

type GridLabels = Record<string, string>;

function blankMissingText(value: unknown): string {
  if (value == null) return "";
  const text = String(value).trim();
  if (!text || text.toLowerCase() === "nan") return "";
  return text;
}
const PRIORITY_SORT_RANK: Record<string, number> = {
  "Priority Urgent": 0,
  "Priority 1": 1,
  "Priority 2": 2,
  "Priority 3": 3,
};

export function compareOperationalPriority(
  left: string | null | undefined,
  right: string | null | undefined,
): number {
  const leftRank = PRIORITY_SORT_RANK[left ?? ""] ?? PRIORITY_SORT_RANK.length;
  const rightRank = PRIORITY_SORT_RANK[right ?? ""] ?? PRIORITY_SORT_RANK.length;
  return leftRank - rightRank;
}

function priorityCellClass(
  params: { data?: OperationalOverviewOrderRow },
): string | undefined {
  const tier = params.data?.highlightPriorityTier;
  if (tier === "red") return "ops-grid-cell-priority-red";
  if (tier === "yellow") return "ops-grid-cell-priority-yellow";
  if (tier === "green") return "ops-grid-cell-priority-green";
  return undefined;
}

function dangerCellClass(
  params: { colDef: { field?: string }; data?: OperationalOverviewOrderRow },
  field: "waitingTime" | "pickingTime" | "packingTime" | "pickingStartTime" | "pickingFinishTime",
): string | undefined {
  const data = params.data;
  if (!data) return undefined;
  if (field === "waitingTime" && data.highlightWaitingTime) return "ops-grid-cell-danger";
  if (field === "pickingTime" && data.highlightPickingTime) return "ops-grid-cell-danger";
  if (field === "pickingStartTime" && data.highlightMissingPickingStart) return "ops-grid-cell-danger";
  if (field === "pickingFinishTime" && data.highlightMissingPickingFinish) return "ops-grid-cell-danger";
  return undefined;
}

function appendInProcessColumns(
  columns: ColDef<OperationalOverviewOrderRow>[],
  labels: GridLabels,
): void {
  columns.push(
    {
      field: "pickingStartTime",
      headerName: labels.pickingStartTime,
      minWidth: 160,
      filter: "agTextColumnFilter",
      cellClass: (params) => dangerCellClass(params, "pickingStartTime"),
    },
    {
      field: "pickingFinishTime",
      headerName: labels.pickingFinishTime,
      minWidth: 160,
      filter: "agTextColumnFilter",
      cellClass: (params) => dangerCellClass(params, "pickingFinishTime"),
    },
    {
      field: "pickingUser",
      headerName: labels.pickingUser,
      minWidth: 130,
      filter: "agTextColumnFilter",
      valueFormatter: (params) => blankMissingText(params.value),
      cellClass: (params) =>
        params.data?.highlightInvalidPickingUser ? "ops-grid-cell-danger" : undefined,
    },
    {
      field: "pickingTime",
      headerName: labels.pickingTime,
      minWidth: 120,
      filter: "agTextColumnFilter",
      cellClass: (params) => dangerCellClass(params, "pickingTime"),
    },
  );
}

export function buildOperationalOverviewColumnDefs(
  sectionKey: OperationalOverviewSectionKey,
  labels: GridLabels,
  options?: {
    includeStatus?: boolean;
    resolveStatusLabel?: (status: string) => string;
  },
): ColDef<OperationalOverviewOrderRow>[] {
  const base: ColDef<OperationalOverviewOrderRow>[] = [
    { field: "clientShortName", headerName: labels.clientShortName, minWidth: 130 },
    { field: "orderNumber", headerName: labels.orderNumber, minWidth: 150 },
    {
      field: "qtySku",
      headerName: labels.qtySku,
      minWidth: 100,
      type: "numericColumn",
      filter: "agNumberColumnFilter",
      valueFormatter: (params) => formatNumber(params.value ?? 0),
    },
    {
      field: "qtyUnits",
      headerName: labels.qtyUnits,
      minWidth: 110,
      type: "numericColumn",
      filter: "agNumberColumnFilter",
      valueFormatter: (params) => formatNumber(params.value ?? 0),
    },
    { field: "orderDate", headerName: labels.orderDate, minWidth: 160, filter: "agTextColumnFilter" },
    {
      field: "requiredDeliveryDate",
      headerName: labels.requiredDeliveryDate,
      minWidth: 160,
      filter: "agTextColumnFilter",
    },
    {
      field: "requiredDespatchDate",
      headerName: labels.requiredDespatchDate,
      minWidth: 160,
      filter: "agTextColumnFilter",
    },
    {
      field: "waitingTime",
      headerName: labels.waitingTime,
      minWidth: 120,
      filter: "agTextColumnFilter",
      cellClass: (params) => dangerCellClass(params, "waitingTime"),
    },
  ];

  if (sectionKey === "in_process" || sectionKey === "finished") {
    appendInProcessColumns(base, labels);
  }

  if (sectionKey === "finished") {
    base.push({
      field: "packingTime",
      headerName: labels.packingTime,
      minWidth: 120,
      filter: "agTextColumnFilter",
      cellClass: (params) => dangerCellClass(params, "packingTime"),
    });
    base.push(
      {
        field: "despatchDate",
        headerName: labels.despatchDate,
        minWidth: 160,
        filter: "agTextColumnFilter",
      },
      {
        field: "despatchUser",
        headerName: labels.despatchUser,
        minWidth: 130,
        filter: "agTextColumnFilter",
        valueFormatter: (params) => blankMissingText(params.value),
      },
    );
  }

  base.push({
    field: "priority",
    headerName: labels.priority,
    minWidth: 130,
    filter: "agTextColumnFilter",
    comparator: (left, right) => compareOperationalPriority(left, right),
    sort: "asc",
    cellClass: (params) => priorityCellClass(params),
  });

  if (options?.includeStatus) {
    base.unshift({
      field: "status",
      headerName: labels.status,
      minWidth: 150,
      filter: "agTextColumnFilter",
      valueFormatter: (params) =>
        options.resolveStatusLabel?.(String(params.value ?? "")) ?? String(params.value ?? ""),
    });
  }

  return base;
}

export const operationalOverviewDefaultColDef: ColDef = {
  sortable: true,
  filter: true,
  resizable: true,
  flex: 1,
  minWidth: 110,
};

export function applySharedColumnState(
  api: { applyColumnState: (params: { state: ColumnState[]; applyOrder?: boolean }) => boolean },
  columnState: ColumnState[] | null,
): void {
  if (!columnState?.length) return;
  api.applyColumnState({ state: columnState, applyOrder: true });
}
