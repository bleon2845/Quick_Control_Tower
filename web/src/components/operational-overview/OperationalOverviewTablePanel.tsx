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
    <div className="ops-table-panel overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ledger-rule px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] bg-ledger-neutral-bg text-ledger-ink-2">
            <Table2 className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate text-[13px] font-semibold text-ledger-ink">
              {t("operationalOverview.tableTitle")} · {sectionTitle}
            </h3>
            <p className="text-[11.5px] text-ledger-ink-3">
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
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs font-semibold text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs font-semibold text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink"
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
