"use client";

import { memo, useCallback, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Table2 } from "lucide-react";
import { compareOperationalPriority } from "@/features/warehouse/components/overview/operationalOverviewGridConfig";
import { buildOperationalOverviewExport } from "@/features/warehouse/components/overview/operationalOverviewExport";
import OverviewMethodology from "@/features/warehouse/components/overview/OverviewMethodology";
import OperationalOverviewStatusGrid from "@/features/warehouse/components/overview/OperationalOverviewStatusGrid";
import type { OperationalOverviewSection } from "@/types/operational-overview";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { EmptyState } from "@/shared/ui/state-message";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = { sections: OperationalOverviewSection[] };

function formatStatusLabel(status: string): string {
  return status.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ").trim();
}

function useOrderReport(sections: OperationalOverviewSection[]) {
  const { t } = useTranslation();

  const resolveStatusLabel = useCallback(
    (status: string) => {
      const labelKey = `operationalOverview.statuses.${status}`;
      const translated = t(labelKey);
      return translated === labelKey ? formatStatusLabel(status) : translated;
    },
    [t],
  );

  const rows = useMemo(
    () =>
      [...sections.flatMap((section) => section.rows)].sort((left, right) =>
        compareOperationalPriority(left.priority, right.priority),
      ),
    [sections],
  );

  const labels = useMemo(
    () => ({
      status: t("operationalOverview.columns.status"),
      clientShortName: t("operationalOverview.columns.clientShortName"),
      orderNumber: t("operationalOverview.columns.orderNumber"),
      qtySku: t("operationalOverview.columns.qtySku"),
      qtyUnits: t("operationalOverview.columns.qtyUnits"),
      orderDate: t("operationalOverview.columns.orderDate"),
      requiredDeliveryDate: t("operationalOverview.columns.requiredDeliveryDate"),
      requiredDespatchDate: t("operationalOverview.columns.requiredDespatchDate"),
      waitingTime: t("operationalOverview.columns.waitingTime"),
      pickingTime: t("operationalOverview.columns.pickingTime"),
      pickingStartTime: t("operationalOverview.columns.pickingStartTime"),
      pickingFinishTime: t("operationalOverview.columns.pickingFinishTime"),
      pickingUser: t("operationalOverview.columns.pickingUser"),
      packingTime: t("operationalOverview.columns.packingTime"),
      despatchDate: t("operationalOverview.columns.despatchDate"),
      despatchUser: t("operationalOverview.columns.despatchUser"),
      priority: t("operationalOverview.columns.priority"),
    }),
    [t],
  );

  return { t, resolveStatusLabel, rows, labels };
}

export function OperationalHourlyLead() {
  return (
    <div className="mb-2">
      <OverviewMethodology />
    </div>
  );
}

function OperationalHourlyOrdersTableInner({ sections }: Props) {
  const { t, resolveStatusLabel, rows, labels } = useOrderReport(sections);
  const [open, setOpen] = useState(false);

  const { columns, exportRows } = useMemo(() => {
    const exported = buildOperationalOverviewExport(rows, labels, "finished");
    const statusHeader = labels.status;
    return {
      columns: [statusHeader, ...exported.columns],
      exportRows: rows.map((row, index) => ({
        [statusHeader]: resolveStatusLabel(row.status),
        ...exported.exportRows[index],
      })),
    };
  }, [labels, resolveStatusLabel, rows]);

  const registerGridApi = useCallback(() => undefined, []);
  const onColumnStateChange = useCallback(() => undefined, []);

  if (rows.length === 0) {
    return <EmptyState title={t("operationalOverview.noRows")} detail={t("operationalOverview.noRows")} />;
  }

  return (
    <div className="ops-table-panel mt-8 overflow-hidden rounded-[6px] border border-cabina-b1 bg-cabina-s1 shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] bg-cabina-s3 text-cabina-t2">
            <Table2 className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="truncate text-[13px] font-semibold text-cabina-t1">{t("operationalOverview.tableTitle")}</h3>
            <p className="text-[11.5px] text-cabina-t2">
              {rows.length.toLocaleString()} {t("operationalOverview.orders")}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <TableCsvExportButton
            rows={exportRows}
            columns={columns}
            totalRows={rows.length}
            downloadFilename="operational-overview-orders.csv"
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-semibold text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1 disabled:cursor-not-allowed disabled:opacity-50"
          />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-semibold text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1"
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
          <OperationalOverviewStatusGrid
            sectionKey="finished"
            rows={rows}
            labels={labels}
            emptyLabel={t("operationalOverview.noRows")}
            includeStatus
            resolveStatusLabel={resolveStatusLabel}
            onColumnStateChange={onColumnStateChange}
            registerGridApi={registerGridApi}
          />
        </div>
      ) : null}
    </div>
  );
}

export default memo(OperationalHourlyOrdersTableInner);
