"use client";

import { memo } from "react";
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
    <div className="relative overflow-hidden rounded-xl border border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60 p-4 sm:p-5">
      <span className="absolute right-3 top-3 h-2 w-2 rounded-full bg-red-400 opacity-80" />
      <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
        {t("operationalOverview.invalidPickingTitle")}
      </p>
      <p className="mt-3 font-display text-4xl font-bold leading-none text-white sm:text-5xl">
        {formatNumber(orderCount)}
      </p>
    </div>
  );
}

export default memo(OperationalOverviewInvalidPickingCardInner);
