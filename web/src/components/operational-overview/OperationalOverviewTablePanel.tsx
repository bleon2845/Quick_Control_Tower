"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import OperationalOverviewGrid from "@/components/operational-overview/OperationalOverviewGrid";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import type {
  OperationalOverviewOrderRow,
  OperationalOverviewSectionKey,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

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
  priority: string;
  noRows: string;
};

type OperationalOverviewTablePanelProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: GridLabels;
  title: string;
};

function buildExportColumns(
  sectionKey: OperationalOverviewSectionKey,
  labels: GridLabels,
): { keys: (keyof OperationalOverviewOrderRow)[]; headers: string[] } {
  const keys: (keyof OperationalOverviewOrderRow)[] = [
    "clientShortName",
    "orderNumber",
    "qtySku",
    "qtyUnits",
    "orderDate",
    "requiredDeliveryDate",
    "requiredDespatchDate",
    "waitingTime",
  ];
  const headers = [
    labels.clientShortName,
    labels.orderNumber,
    labels.qtySku,
    labels.qtyUnits,
    labels.orderDate,
    labels.requiredDeliveryDate,
    labels.requiredDespatchDate,
    labels.waitingTime,
  ];

  if (sectionKey === "in_process") {
    keys.push("pickingStartTime", "pickingFinishTime", "pickingUser", "pickingTime");
    headers.push(
      labels.pickingStartTime,
      labels.pickingFinishTime,
      labels.pickingUser,
      labels.pickingTime,
    );
  }

  keys.push("priority");
  headers.push(labels.priority);

  return { keys, headers };
}

function rowsToExportRecords(
  rows: OperationalOverviewOrderRow[],
  keys: (keyof OperationalOverviewOrderRow)[],
  headers: string[],
): Record<string, unknown>[] {
  return rows.map((row) => {
    const record: Record<string, unknown> = {};
    keys.forEach((key, index) => {
      record[headers[index]] = row[key] ?? "";
    });
    return record;
  });
}

export default function OperationalOverviewTablePanel({
  sectionKey,
  rows,
  labels,
  title,
}: OperationalOverviewTablePanelProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const { keys, headers } = useMemo(
    () => buildExportColumns(sectionKey, labels),
    [sectionKey, labels],
  );

  const exportRows = useMemo(
    () => rowsToExportRecords(rows, keys, headers),
    [rows, keys, headers],
  );

  const downloadFilename = `operational-overview-${sectionKey}.csv`;
  const rowCount = rows.length;

  return (
    <div className="glass-card mb-1 overflow-hidden border-quick-yellow/15">
      <div className="flex w-full flex-wrap items-center justify-between gap-3 px-4 py-3">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex min-w-0 flex-1 items-center justify-between gap-3 text-left transition hover:opacity-90"
          aria-expanded={open}
        >
          <div className="min-w-0">
            <h3 className="truncate font-semibold text-white">{title}</h3>
            <p className="text-xs text-quick-gray-light">
              {rowCount.toLocaleString()} {t("operationalOverview.tableRows")}
            </p>
          </div>
          {open ? (
            <ChevronUp className="h-5 w-5 shrink-0 text-quick-yellow" />
          ) : (
            <ChevronDown className="h-5 w-5 shrink-0 text-quick-yellow" />
          )}
        </button>

        <div className="flex shrink-0 items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <TableCsvExportButton
            rows={exportRows}
            columns={headers}
            totalRows={rowCount}
            downloadFilename={downloadFilename}
            className="btn-secondary px-3 py-1.5 text-xs"
          />
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="btn-secondary px-3 py-1.5 text-xs"
            aria-expanded={open}
          >
            {open ? t("operationalOverview.collapseTable") : t("operationalOverview.expandTable")}
          </button>
        </div>
      </div>

      {open ? (
        <div className="border-t border-quick-yellow/15 p-3 sm:p-4">
          {rowCount === 0 ? (
            <p className="py-8 text-center text-sm text-quick-gray-light">{labels.noRows}</p>
          ) : (
            <OperationalOverviewGrid sectionKey={sectionKey} rows={rows} labels={labels} />
          )}
        </div>
      ) : null}
    </div>
  );
}
