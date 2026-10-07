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

const EDGE: Record<OperationalOverviewSectionKey, string> = {
  unprocessed: "border-l-[#FDD402]",
  in_process: "border-l-ledger-neutral",
  finished: "border-l-ledger-pos",
};

function DeltaBadge({ section }: { section: OperationalOverviewSectionTotals }) {
  const { t } = useTranslation();

  if (section.deltaOrders === null || section.deltaDirection === null) {
    return (
      <p className="mt-3 border-t border-ledger-rule-soft pt-3 text-[11.5px] text-ledger-ink-3">
        {t("operationalOverview.noPreviousSnapshot")}
      </p>
    );
  }

  const isUp = section.deltaDirection === "up";
  const isDown = section.deltaDirection === "down";
  const Icon = isUp ? TrendingUp : isDown ? TrendingDown : Minus;
  const badgeClass = isUp
    ? "bg-ledger-pos-bg text-ledger-pos"
    : isDown
      ? "bg-ledger-neg-bg text-ledger-neg"
      : "bg-ledger-neutral-bg text-ledger-ink-2";

  return (
    <div className="mt-3 flex items-center justify-between gap-3 border-t border-ledger-rule-soft pt-3">
      <span className={`inline-flex items-center gap-1.5 rounded-[4px] px-1.5 py-0.5 text-[11.5px] font-semibold ${badgeClass}`}>
        <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
        {section.deltaOrders > 0 ? "+" : ""}
        {formatNumber(section.deltaOrders)} {t("operationalOverview.orders")}
        {section.deltaSharePct !== null ? (
          <span>
            {section.deltaSharePct > 0 ? "+" : ""}
            {section.deltaSharePct.toFixed(1)}%
          </span>
        ) : null}
      </span>
      {section.newOrdersSinceLastSync !== null && section.newOrdersSinceLastSync > 0 ? (
        <span className="text-[11.5px] text-ledger-ink-3">
          {t("operationalOverview.newOrders")}: {formatNumber(section.newOrdersSinceLastSync)}
        </span>
      ) : null}
    </div>
  );
}

function OperationalOverviewSectionCardInner({ section }: OperationalOverviewSectionCardProps) {
  const { t } = useTranslation();
  const share = Math.min(100, Math.max(0, section.sharePct));

  return (
    <article
      className={`overflow-hidden rounded-[6px] border border-ledger-rule border-l-[3px] bg-ledger-surface p-4 shadow-[0_1px_2px_rgba(28,27,25,0.05)] ${EDGE[section.key]}`}
    >
      <p className="text-[11px] font-semibold uppercase tracking-wider text-ledger-ink-2">
        {t(`operationalOverview.sections.${section.key as OperationalOverviewSectionKey}`)}
      </p>
      <p className="mt-2 font-sans text-[34px] font-semibold tabular-nums leading-none text-ledger-ink">
        {formatNumber(section.orderCount)}
      </p>
      <div className="mt-2">
        <p className="text-[12px] font-semibold text-ledger-ink-2">{section.sharePct.toFixed(1)}%</p>
        <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-ledger-rule-soft">
          <div className="h-full bg-ledger-ink" style={{ width: `${share}%` }} />
        </div>
      </div>
      <p className="mt-3 text-[11.5px] text-ledger-ink-2">
        {t("operationalOverview.lines")}{" "}
        <span className="font-semibold text-ledger-ink">{formatNumber(section.lineCount)}</span>
        <span className="mx-2 text-ledger-ink-3">·</span>
        {t("operationalOverview.overviewUnits")}{" "}
        <span className="font-semibold text-ledger-ink">{formatNumber(section.unitCount)}</span>
      </p>
      <DeltaBadge section={section} />
    </article>
  );
}

export default memo(OperationalOverviewSectionCardInner);
