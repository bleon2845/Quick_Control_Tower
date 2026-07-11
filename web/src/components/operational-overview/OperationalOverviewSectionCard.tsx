"use client";

import { memo } from "react";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { formatNumber } from "@/lib/kpiFormat";
import type {
  OperationalOverviewSectionKey,
  OperationalOverviewSectionTotals,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewSectionCardProps = {
  section: OperationalOverviewSectionTotals;
};

function DeltaBadge({ section }: { section: OperationalOverviewSectionTotals }) {
  const { t } = useTranslation();
  const isFinished = section.key === "finished";

  if (section.deltaOrders === null || section.deltaDirection === null) {
    return (
      <p className={`mt-3 text-xs ${isFinished ? "text-white" : "text-quick-gray-light"}`}>
        {t("operationalOverview.noPreviousSnapshot")}
      </p>
    );
  }

  const isUp = section.deltaDirection === "up";
  const isDown = section.deltaDirection === "down";
  const Icon = isUp ? TrendingUp : isDown ? TrendingDown : Minus;
  const toneClass = isFinished
    ? "text-white"
    : isUp
      ? "text-emerald-400"
      : isDown
        ? "text-red-400"
        : "text-quick-gray-light";

  return (
    <div className={`mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs ${toneClass}`}>
      <span className="inline-flex items-center gap-1 font-semibold">
        <Icon className="h-3.5 w-3.5" aria-hidden />
        {section.deltaOrders > 0 ? "+" : ""}
        {formatNumber(section.deltaOrders)} {t("operationalOverview.orders")}
      </span>
      {section.deltaSharePct !== null ? (
        <span>
          {section.deltaSharePct > 0 ? "+" : ""}
          {section.deltaSharePct.toFixed(1)} {t("operationalOverview.sharePoints")}
        </span>
      ) : null}
      {section.newOrdersSinceLastSync !== null && section.newOrdersSinceLastSync > 0 ? (
        <span className={isFinished ? "text-white/80" : "text-quick-gray-light"}>
          {t("operationalOverview.newOrders")}: {formatNumber(section.newOrdersSinceLastSync)}
        </span>
      ) : null}
    </div>
  );
}

function OperationalOverviewSectionCardInner({ section }: OperationalOverviewSectionCardProps) {
  const { t } = useTranslation();
  const isFinished = section.key === "finished";

  return (
    <article className="overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-[#1c2030] via-[#151821] to-[#101218] p-5 shadow-xl shadow-black/30 sm:p-6">
      <p className={`text-xs font-medium uppercase tracking-wider ${isFinished ? "text-white" : "text-quick-gray-light"}`}>
        {t(`operationalOverview.sections.${section.key as OperationalOverviewSectionKey}`)}
      </p>
      <div className="mt-2 flex items-end justify-between gap-3">
        <p className="font-display text-4xl font-bold leading-none text-white sm:text-5xl">
          {formatNumber(section.orderCount)}
        </p>
        <p className={`text-sm font-semibold ${isFinished ? "text-white" : "text-quick-yellow"}`}>
          {section.sharePct.toFixed(1)}%
        </p>
      </div>
      <div className={`mt-3 space-y-1 text-sm ${isFinished ? "text-white/80" : "text-quick-gray-light"}`}>
        <p>
          {t("operationalOverview.lines")}:{" "}
          <span className="font-semibold text-white">{formatNumber(section.lineCount)}</span>
        </p>
        <p>
          {t("operationalOverview.overviewUnits")}:{" "}
          <span className="font-semibold text-white">{formatNumber(section.unitCount)}</span>
        </p>
      </div>
      <DeltaBadge section={section} />
    </article>
  );
}

export default memo(OperationalOverviewSectionCardInner);
