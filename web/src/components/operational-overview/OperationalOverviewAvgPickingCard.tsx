"use client";

import { memo } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewAvgPickingCardProps = {
  label: string | null;
};

function OperationalOverviewAvgPickingCardInner({ label }: OperationalOverviewAvgPickingCardProps) {
  const { t } = useTranslation();

  return (
    <div className="relative overflow-hidden rounded-xl border border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/10 to-quick-black/60 p-4 sm:p-5">
      <span className="absolute right-3 top-3 h-2 w-2 rounded-full bg-quick-yellow opacity-80" />
      <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
        {t("operationalOverview.avgPickingPerOrderTitle")}
      </p>
      <p className="mt-3 font-display text-4xl font-bold leading-none text-white sm:text-5xl">
        {label ?? "—"}
      </p>
    </div>
  );
}

export default memo(OperationalOverviewAvgPickingCardInner);
