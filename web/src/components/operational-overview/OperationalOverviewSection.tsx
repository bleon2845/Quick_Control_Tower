"use client";

import OperationalOverviewTablePanel from "@/components/operational-overview/OperationalOverviewTablePanel";
import OperationalStatusCard from "@/components/operational-overview/OperationalStatusCard";
import type { OperationalOverviewSection } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

function formatStatusLabel(status: string): string {
  return status
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .trim();
}

function statusTranslationKey(status: string): string {
  return `operationalOverview.statuses.${status}`;
}

type OperationalOverviewSectionProps = {
  section: OperationalOverviewSection;
};

export default function OperationalOverviewSectionView({ section }: OperationalOverviewSectionProps) {
  const { t } = useTranslation();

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
    priority: t("operationalOverview.columns.priority"),
    noRows: t("operationalOverview.noRows"),
  };

  const sectionTitleKey = `operationalOverview.sections.${section.key}`;

  return (
    <section className="mb-10">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3 border-b border-quick-yellow/20 pb-3">
        <h2 className="font-display text-xl font-bold uppercase tracking-wide text-quick-yellow sm:text-2xl">
          {t(sectionTitleKey)}
        </h2>
        <p className="text-xs text-quick-gray-light">
          {section.rows.length.toLocaleString()} {t("operationalOverview.orders")}
        </p>
      </div>

      <div
        className={`mb-5 grid gap-3 ${
          section.key === "finished"
            ? "grid-cols-1 sm:max-w-xs"
            : section.key === "in_process"
              ? "grid-cols-1 sm:grid-cols-3"
              : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-5"
        }`}
      >
        {section.cards.map((card) => {
          const labelKey = statusTranslationKey(card.status);
          const translated = t(labelKey);
          const label = translated === labelKey ? formatStatusLabel(card.status) : translated;

          return (
            <OperationalStatusCard
              key={card.status}
              label={label}
              orderCount={card.orderCount}
              itemQuantitySum={card.itemQuantitySum}
              itemSkuSum={card.itemSkuSum}
              avgDurationLabel={card.avgDurationLabel}
              accent={card.accent}
              unitsLabel={t("operationalOverview.units")}
              skuLabel={t("operationalOverview.itemSku")}
            />
          );
        })}
      </div>

      {section.key !== "finished" ? (
        <OperationalOverviewTablePanel
          sectionKey={section.key}
          rows={section.rows}
          labels={gridLabels}
          title={t("operationalOverview.ordersTable")}
        />
      ) : null}
    </section>
  );
}
