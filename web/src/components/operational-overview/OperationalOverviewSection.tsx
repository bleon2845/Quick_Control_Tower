"use client";

import {
  ClipboardList,
  Hourglass,
  Inbox,
  Package,
  PackageCheck,
  PackageX,
  Play,
  Printer,
  ShieldAlert,
  Truck,
  type LucideIcon,
} from "lucide-react";
import OperationalOverviewAvgPickingCard from "@/components/operational-overview/OperationalOverviewAvgPickingCard";
import OperationalOverviewInvalidPickingCard from "@/components/operational-overview/OperationalOverviewInvalidPickingCard";
import OperationalOverviewOrderArrivalChart from "@/components/operational-overview/OperationalOverviewOrderArrivalChart";
import OperationalOverviewPickingChart from "@/components/operational-overview/OperationalOverviewPickingChart";
import OperationalOverviewTablePanel from "@/components/operational-overview/OperationalOverviewTablePanel";
import OperationalStatusCard from "@/components/operational-overview/OperationalStatusCard";
import type { OperationalOverviewSection } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

const STATUS_ICONS: Record<string, LucideIcon> = {
  FRAUDRISK: ShieldAlert,
  ONBACKORDER: PackageX,
  NEW: Inbox,
  PRINTED: Printer,
  AWAITINGPICKING: Hourglass,
  PICKINGSTARTED: Play,
  PICKED: PackageCheck,
  PACKED: Package,
  DESPATCHED: Truck,
};

function formatStatusLabel(status: string): string {
  return status.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ").trim();
}

function statusTranslationKey(status: string): string {
  return `operationalOverview.statuses.${status}`;
}

type OperationalOverviewSectionProps = {
  section: OperationalOverviewSection;
};

export default function OperationalOverviewSectionView({ section }: OperationalOverviewSectionProps) {
  const { t } = useTranslation();

  const resolveStatusLabel = (status: string) => {
    const labelKey = statusTranslationKey(status);
    const translated = t(labelKey);
    return translated === labelKey ? formatStatusLabel(status) : translated;
  };

  const gridLabels = {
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
    noRows: t("operationalOverview.noRows"),
  };

  return (
    <section className="mb-10">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3 border-b border-quick-yellow/20 pb-3">
        <h2 className="font-display text-xl font-bold uppercase tracking-wide text-quick-yellow sm:text-2xl">
          {t(`operationalOverview.sections.${section.key}`)}
        </h2>
        <p className="text-xs text-quick-gray-light">
          {section.rows.length.toLocaleString()} {t("operationalOverview.orders")}
        </p>
      </div>

      <div
        className={`mb-5 grid gap-3 ${
          section.key === "finished"
            ? "grid-cols-1 sm:grid-cols-3 lg:max-w-4xl"
            : section.key === "in_process"
              ? "grid-cols-1 sm:grid-cols-3"
              : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-5"
        }`}
      >
        {section.cards.map((card) => {
          const label = resolveStatusLabel(card.status);

          return (
            <OperationalStatusCard
              key={card.status}
              label={label}
              orderCount={card.orderCount}
              lineCount={card.lineCount}
              itemQuantitySum={card.itemQuantitySum}
              avgDurationLabel={card.avgDurationLabel}
              accent={card.accent}
              priorityBreakdown={card.priorityBreakdown}
              timeLabel={t("operationalOverview.cardTime")}
              linesLabel={t("operationalOverview.lines")}
              unitsLabel={t("operationalOverview.overviewUnits")}
              icon={STATUS_ICONS[card.status] ?? ClipboardList}
            />
          );
        })}

        {section.key === "finished" && section.invalidPicking ? (
          <OperationalOverviewInvalidPickingCard orderCount={section.invalidPicking.orderCount} />
        ) : null}

        {section.key === "finished" && section.avgPickingPerOrder ? (
          <OperationalOverviewAvgPickingCard label={section.avgPickingPerOrder.label} />
        ) : null}
      </div>

      {section.key === "unprocessed" && section.charts?.orderArrivalHourly ? (
        <OperationalOverviewOrderArrivalChart
          orderArrival={section.charts.orderArrivalHourly}
          resolveStatusLabel={resolveStatusLabel}
        />
      ) : null}

      {section.key === "finished" && section.charts?.pickingHourly ? (
        <OperationalOverviewPickingChart pickingHourly={section.charts.pickingHourly} />
      ) : null}

      <OperationalOverviewTablePanel
        sectionKey={section.key}
        rows={section.rows}
        labels={gridLabels}
        resolveStatusLabel={resolveStatusLabel}
      />
    </section>
  );
}
