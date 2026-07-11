import { formatNumber } from "@/lib/kpiFormat";
import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

export type OperationalOverviewColumnKey =
  | "clientShortName"
  | "orderNumber"
  | "qtySku"
  | "qtyUnits"
  | "orderDate"
  | "requiredDeliveryDate"
  | "requiredDespatchDate"
  | "waitingTime"
  | "pickingStartTime"
  | "pickingFinishTime"
  | "pickingUser"
  | "pickingTime"
  | "priority";

export type OperationalOverviewColumn = {
  key: OperationalOverviewColumnKey;
  label: string;
  align: "left" | "right";
  dangerField?: "waitingTime" | "pickingTime" | "priority";
  format?: (row: OperationalOverviewOrderRow) => string;
};

type GridLabels = Record<string, string>;

function textValue(value: unknown): string {
  if (value == null || value === "") return "—";
  return String(value);
}

export function getOperationalOverviewColumns(
  sectionKey: OperationalOverviewSectionKey,
  labels: GridLabels,
): OperationalOverviewColumn[] {
  const base: OperationalOverviewColumn[] = [
    { key: "clientShortName", label: labels.clientShortName, align: "left" },
    { key: "orderNumber", label: labels.orderNumber, align: "left" },
    {
      key: "qtySku",
      label: labels.qtySku,
      align: "right",
      format: (row) => formatNumber(row.qtySku),
    },
    {
      key: "qtyUnits",
      label: labels.qtyUnits,
      align: "right",
      format: (row) => formatNumber(row.qtyUnits),
    },
    {
      key: "orderDate",
      label: labels.orderDate,
      align: "left",
      format: (row) => textValue(row.orderDate),
    },
    {
      key: "requiredDeliveryDate",
      label: labels.requiredDeliveryDate,
      align: "left",
      format: (row) => textValue(row.requiredDeliveryDate),
    },
    {
      key: "requiredDespatchDate",
      label: labels.requiredDespatchDate,
      align: "left",
      format: (row) => textValue(row.requiredDespatchDate),
    },
    {
      key: "waitingTime",
      label: labels.waitingTime,
      align: "right",
      dangerField: "waitingTime",
      format: (row) => textValue(row.waitingTime),
    },
  ];

  if (sectionKey === "in_process") {
    base.push(
      {
        key: "pickingStartTime",
        label: labels.pickingStartTime,
        align: "left",
        format: (row) => textValue(row.pickingStartTime),
      },
      {
        key: "pickingFinishTime",
        label: labels.pickingFinishTime,
        align: "left",
        format: (row) => textValue(row.pickingFinishTime),
      },
      {
        key: "pickingUser",
        label: labels.pickingUser,
        align: "left",
        format: (row) => textValue(row.pickingUser),
      },
      {
        key: "pickingTime",
        label: labels.pickingTime,
        align: "right",
        dangerField: "pickingTime",
        format: (row) => textValue(row.pickingTime),
      },
    );
  }

  base.push({
    key: "priority",
    label: labels.priority,
    align: "left",
    dangerField: "priority",
    format: (row) => textValue(row.priority),
  });

  return base;
}

export function groupRowsByStatus(
  rows: OperationalOverviewOrderRow[],
): { status: string; rows: OperationalOverviewOrderRow[] }[] {
  const order: string[] = [];
  const map = new Map<string, OperationalOverviewOrderRow[]>();

  for (const row of rows) {
    const status = row.status || "UNKNOWN";
    if (!map.has(status)) {
      map.set(status, []);
      order.push(status);
    }
    map.get(status)!.push(row);
  }

  return order.map((status) => ({ status, rows: map.get(status)! }));
}

export function isDangerCell(
  row: OperationalOverviewOrderRow,
  field: "waitingTime" | "pickingTime" | "priority",
): boolean {
  if (field === "waitingTime") return row.highlightWaitingTime;
  if (field === "pickingTime") return row.highlightPickingTime;
  return row.highlightPriorityUrgent;
}
