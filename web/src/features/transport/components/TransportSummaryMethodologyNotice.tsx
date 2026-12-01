"use client";

import { Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function TransportSummaryMethodologyNotice() {
  const { t } = useTranslation();
  const blocks = [
    ["brokerage.summaryPanel.methodologyPeriodTitle", "brokerage.summaryPanel.methodologyPeriodBody"],
    ["brokerage.summaryPanel.methodologyRevenueTitle", "brokerage.summaryPanel.methodologyRevenueBody"],
    ["brokerage.summaryPanel.methodologyGpTitle", "brokerage.summaryPanel.methodologyGpBody"],
    ["brokerage.summaryPanel.methodologyStagesTitle", "brokerage.summaryPanel.methodologyStagesBody"],
    ["brokerage.summaryPanel.methodologyWaitingTitle", "brokerage.summaryPanel.methodologyWaitingBody"],
    ["brokerage.summaryPanel.methodologyLinesTitle", "brokerage.summaryPanel.methodologyLinesBody"],
  ];

  return (
    <details className="mb-4 rounded-xl border border-cabina-b1 bg-cabina-s2 px-4 py-3">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-[13px] font-semibold text-cabina-t1">
        <Info className="h-4 w-4 text-cabina-t2" aria-hidden />
        {t("brokerage.summaryPanel.methodologyTitle")}
      </summary>
      <div className="mt-3 space-y-3 text-[13px] text-cabina-t2">
        {blocks.map(([title, body]) => (
          <div key={title}>
            <p className="font-semibold text-cabina-t1">{t(title)}</p>
            <p>{t(body)}</p>
          </div>
        ))}
      </div>
    </details>
  );
}
