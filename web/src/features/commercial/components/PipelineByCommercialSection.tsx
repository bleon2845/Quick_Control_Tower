"use client";

import { useMemo } from "react";
import { pipelineDumbbellOption } from "@/components/commercial/charts/options";
import { CommercialChartPanel } from "@/features/commercial/components/CommercialChart";
import { CommercialMetricCard } from "@/features/commercial/components/CommercialMetricCard";
import PipelineByCommercialTablePanel from "@/features/commercial/components/PipelineByCommercialTablePanel";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { SectionTitle } from "@/shared/ui/section-title";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialPipelineByCommercial } from "@/types/commercial";

type Props = {
  data?: CommercialPipelineByCommercial | null;
};

const WHITE = "#FFFFFF";
const YELLOW = "#FDD402";

function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

export default function PipelineByCommercialSection({ data }: Props) {
  const { t } = useTranslation();
  const rows = data?.rows ?? [];
  const totals = data?.totals;

  const chartOption = useMemo(
    () => (rows.length ? pipelineDumbbellOption(rows) : null),
    [rows],
  );

  const chartHeight = Math.max(320, Math.min(560, 80 + rows.length * 52));

  if (!totals && !rows.length) {
    return (
      <div className="mb-6">
        <SectionTitle title={t("commercial.pipeline.title")} />
        <p className="text-sm text-quick-gray-light">{t("commercial.pipeline.empty")}</p>
      </div>
    );
  }

  const openDeals = totals?.openDeals ?? 0;
  const wonDeals = totals?.wonDeals ?? totals?.closedDeals ?? 0;
  const pipelineAmount = totals?.pipelineAmount ?? totals?.totalAmount ?? 0;
  const wonAmount = totals?.wonAmount ?? totals?.closedAmount ?? 0;
  const conversionPct = totals?.conversionPct ?? 0;

  return (
    <div className="mb-6">
      <SectionTitle title={t("commercial.pipeline.title")} />

      <div className="mb-6 grid items-stretch gap-4 lg:grid-cols-[minmax(220px,280px)_minmax(0,1fr)]">
        <div className="flex min-h-0 flex-col gap-2">
          <CommercialMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.totalGenerated")}
            value={formatUsd(pipelineAmount)}
            accentColor={WHITE}
            subtitle={`${formatNumber(openDeals)} Open + ${formatNumber(wonDeals)} Won`}
          />
          <CommercialMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.totalClosed")}
            value={formatUsd(wonAmount)}
            accentColor={YELLOW}
            subtitle={`${formatNumber(wonDeals)} ${t("commercial.pipeline.wonDealsLabel")}`}
          />
          <CommercialMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.teamConversion")}
            value={formatPct(conversionPct)}
            accentColor={WHITE}
            subtitle={t("commercial.pipeline.conversionHint")}
          />
        </div>

        <CommercialChartPanel
          title={t("commercial.pipeline.chartTitle")}
          option={chartOption}
          height={chartHeight}
          exportFilename="commercial-pipeline-by-commercial"
          emptyMessage={t("commercial.noChartData")}
          label={t("commercial.pipeline.chartTitle")}
        />
      </div>

      <PipelineByCommercialTablePanel rows={rows} />
    </div>
  );
}
