"use client";

import OperationalOverviewMethodologyNotice from "@/components/operational-overview/OperationalOverviewMethodologyNotice";
import OperationalOverviewOverviewBoard from "@/components/operational-overview/OperationalOverviewOverviewBoard";
import type { OperationalOverviewOverview } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewSummarySectionProps = {
  overview: OperationalOverviewOverview;
};

export default function OperationalOverviewSummarySection({
  overview,
}: OperationalOverviewSummarySectionProps) {
  const { t } = useTranslation();

  return (
    <section className="mb-10">
      <div className="mb-4 border-b border-quick-yellow/20 pb-3">
        <h2 className="font-display text-xl font-bold uppercase tracking-wide text-quick-yellow sm:text-2xl">
          {t("operationalOverview.sections.overview")}
        </h2>
      </div>

      <OperationalOverviewMethodologyNotice />
      <OperationalOverviewOverviewBoard overview={overview} />
    </section>
  );
}
