"use client";

import { useMemo } from "react";
import FinanceMetricCard from "@/components/finance/FinanceMetricCard";
import { formatUsd } from "@/components/finance/FinanceMetricCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { pipelineDumbbellOption } from "@/components/commercial/charts/options";
import PipelineByCommercialTablePanel from "@/components/commercial/PipelineByCommercialTablePanel";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import { LEDGER_COLORS } from "@/components/kpi/charts/theme";
import type { CommercialPipelineByCommercial } from "@/types/commercial";

type Props = {
  data?: CommercialPipelineByCommercial | null;
};

const WHITE = LEDGER_COLORS.surface;
const YELLOW = LEDGER_COLORS.midBar;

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
        <SectionTitle>{t("commercial.pipeline.title")}</SectionTitle>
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
      <SectionTitle>{t("commercial.pipeline.title")}</SectionTitle>

      <div className="mb-6 grid items-stretch gap-4 lg:grid-cols-[minmax(220px,280px)_minmax(0,1fr)]">
        <div className="flex min-h-0 flex-col gap-2">
          <FinanceMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.totalGenerated")}
            value={formatUsd(pipelineAmount)}
            accentColor={WHITE}
            subtitle={`${formatNumber(openDeals)} Open + ${formatNumber(wonDeals)} Won`}
          />
          <FinanceMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.totalClosed")}
            value={formatUsd(wonAmount)}
            accentColor={YELLOW}
            subtitle={`${formatNumber(wonDeals)} ${t("commercial.pipeline.wonDealsLabel")}`}
          />
          <FinanceMetricCard
            className="flex-1 justify-center"
            title={t("commercial.pipeline.teamConversion")}
            value={formatPct(conversionPct)}
            accentColor={WHITE}
            subtitle={t("commercial.pipeline.conversionHint")}
          />
        </div>

        <ChartCard
          title={t("commercial.pipeline.chartTitle")}
          exportFilename="commercial-pipeline-by-commercial"
          height={chartHeight}
        >
          {chartOption ? (
            <LazyEChart option={chartOption} height={chartHeight} skeletonVariant="bar" />
          ) : (
            <p className="py-8 text-center text-sm text-quick-gray-light">
              {t("commercial.noChartData")}
            </p>
          )}
        </ChartCard>
      </div>

      <PipelineByCommercialTablePanel rows={rows} />
    </div>
  );
}
