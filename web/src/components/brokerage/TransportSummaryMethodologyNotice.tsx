"use client";

import { Info } from "lucide-react";
import OperationalOverviewDisclosure from "@/components/operational-overview/OperationalOverviewDisclosure";
import { useTranslation } from "@/i18n/LanguageProvider";

/** Expandable methodology: how Transport Summary metrics are measured. */
export default function TransportSummaryMethodologyNotice() {
  const { t } = useTranslation();

  return (
    <OperationalOverviewDisclosure
      title={t("brokerage.summaryPanel.methodologyTitle")}
      icon={<Info className="h-5 w-5" aria-hidden />}
      tone="sky"
    >
      <div className="space-y-4">
        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyPeriodTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyPeriodBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyRevenueTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyRevenueBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyGpTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyGpBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyStagesTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyStagesBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyWaitingTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyWaitingBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("brokerage.summaryPanel.methodologyLinesTitle")}</p>
          <p>{t("brokerage.summaryPanel.methodologyLinesBody")}</p>
        </div>
      </div>
    </OperationalOverviewDisclosure>
  );
}
