import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";

type GridLabels = {
  clientShortName: string;
  orderNumber: string;
  qtySku: string;
  qtyUnits: string;
  orderDate: string;
  requiredDeliveryDate: string;
  requiredDespatchDate: string;
  waitingTime: string;
  pickingTime: string;
  pickingStartTime: string;
  pickingFinishTime: string;
  pickingUser: string;
  packingTime: string;
  despatchDate: string;
  despatchUser: string;
  priority: string;
};

const BASE_FIELDS = [
  "clientShortName",
  "orderNumber",
  "qtySku",
  "qtyUnits",
  "orderDate",
  "requiredDeliveryDate",
  "requiredDespatchDate",
  "waitingTime",
] as const;

const IN_PROCESS_FIELDS = [
  "pickingStartTime",
  "pickingFinishTime",
  "pickingUser",
  "pickingTime",
] as const;

const FINISHED_EXTRA_FIELDS = ["packingTime", "despatchDate", "despatchUser"] as const;

function resolveExportFields(sectionKey: OperationalOverviewSectionKey): readonly string[] {
  if (sectionKey === "in_process") {
    return [...BASE_FIELDS, ...IN_PROCESS_FIELDS, "priority"];
  }
  if (sectionKey === "finished") {
    return [...BASE_FIELDS, ...IN_PROCESS_FIELDS, ...FINISHED_EXTRA_FIELDS, "priority"];
  }
  return [...BASE_FIELDS, "priority"];
}

export function buildOperationalOverviewExport(
  rows: OperationalOverviewOrderRow[],
  labels: GridLabels,
  sectionKey: OperationalOverviewSectionKey,
): { columns: string[]; exportRows: Record<string, unknown>[] } {
  const fields = resolveExportFields(sectionKey);
  const columns = fields.map((field) => labels[field as keyof GridLabels]);

  const exportRows = rows.map((row) => {
    const record: Record<string, unknown> = {};
    fields.forEach((field, index) => {
      const value = row[field as keyof OperationalOverviewOrderRow];
      const text = value == null ? "" : String(value).trim();
      record[columns[index]] = text.toLowerCase() === "nan" ? "" : (value ?? "");
    });
    return record;
  });

  return { columns, exportRows };
}
