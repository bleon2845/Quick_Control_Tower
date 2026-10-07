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

  const orderCount = overview.sections.reduce((sum, item) => sum + item.orderCount, 0);

  return (
    <section className="mb-10">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-2 border-t-2 border-ledger-ink pt-3">
        <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
          {t("operationalOverview.sections.overview")}
        </h2>
        <p className="text-[11.5px] text-ledger-ink-3">
          {orderCount.toLocaleString()} {t("operationalOverview.orders")}
        </p>
      </div>

      <OperationalOverviewMethodologyNotice />
      <OperationalOverviewOverviewBoard overview={overview} />
    </section>
  );
}
