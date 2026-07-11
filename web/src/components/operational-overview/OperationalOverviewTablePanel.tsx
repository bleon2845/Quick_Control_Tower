"use client";

import { memo, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import OperationalOverviewGrid from "@/components/operational-overview/OperationalOverviewGrid";
import { buildOperationalOverviewExport } from "@/components/operational-overview/operationalOverviewExport";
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
  packingTime: string;
  despatchDate: string;
  despatchUser: string;
  priority: string;
  noRows: string;
};

type OperationalOverviewTablePanelProps = {
  sectionKey: OperationalOverviewSectionKey;
  rows: OperationalOverviewOrderRow[];
  labels: GridLabels;
  resolveStatusLabel: (status: string) => string;
};

function OperationalOverviewTablePanelInner({
  sectionKey,
  rows,
  labels,
  resolveStatusLabel,
}: OperationalOverviewTablePanelProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const { columns, exportRows } = useMemo(
    () => buildOperationalOverviewExport(rows, labels, sectionKey),
    [labels, rows, sectionKey],
  );

  const downloadFilename = `operational-overview-${sectionKey}.csv`;
  const sectionTitle = t(`operationalOverview.sections.${sectionKey}`);

  if (rows.length === 0) return null;

  return (
    <div className="ops-table-panel overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80 shadow-lg shadow-black/30 backdrop-blur-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-quick-yellow/15 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Table2 className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate font-display text-sm font-bold uppercase tracking-wide text-white sm:text-base">
              {t("operationalOverview.tableTitle")} · {sectionTitle}
            </h3>
            <p className="text-xs text-quick-gray-light">
              {rows.length.toLocaleString()} {t("operationalOverview.orders")}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={columns}
            totalRows={rows.length}
            downloadFilename={downloadFilename}
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 bg-quick-black/40 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-white transition hover:border-quick-yellow/30 hover:bg-quick-yellow/10 hover:text-quick-yellow"
            aria-expanded={open}
          >
            {open ? (
              <>
                <ChevronUp className="h-4 w-4" aria-hidden />
                {t("operationalOverview.hideTable")}
              </>
            ) : (
              <>
                <ChevronDown className="h-4 w-4" aria-hidden />
                {t("operationalOverview.showTable")}
              </>
            )}
          </button>
        </div>
      </div>

      {open ? (
        <div className="ops-table-panel-body px-3 py-3 sm:px-4 sm:py-4">
          <OperationalOverviewGrid
            sectionKey={sectionKey}
            rows={rows}
            labels={labels}
            resolveStatusLabel={resolveStatusLabel}
            groupStatusLabel={t("operationalOverview.groupStatus")}
            ordersLabel={t("operationalOverview.orders")}
          />
        </div>
      ) : null}
    </div>
  );
}

export default memo(OperationalOverviewTablePanelInner);
