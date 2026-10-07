"use client";

import { memo } from "react";
import { TriangleAlert } from "lucide-react";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewInvalidPickingCardProps = {
  orderCount: number;
};

function OperationalOverviewInvalidPickingCardInner({
  orderCount,
}: OperationalOverviewInvalidPickingCardProps) {
  const { t } = useTranslation();

  return (
    <div className="overflow-hidden rounded-[6px] border border-ledger-rule border-l-[3px] border-l-ledger-neg bg-ledger-surface p-4 shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
      <div className="flex items-start justify-between gap-3">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-ledger-ink-2">
          {t("operationalOverview.invalidPickingTitle")}
        </p>
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] bg-ledger-neg-bg text-ledger-neg">
          <TriangleAlert className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
        </span>
      </div>
      <p className="mt-3 font-sans text-[30px] font-semibold tabular-nums leading-none text-ledger-ink">
        {formatNumber(orderCount)}
      </p>
    </div>
  );
}

export default memo(OperationalOverviewInvalidPickingCardInner);
