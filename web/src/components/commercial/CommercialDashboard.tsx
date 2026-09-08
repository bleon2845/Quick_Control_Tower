"use client";

import { useCallback, useMemo } from "react";
import { useRouter } from "next/navigation";
import { apiGetCommercialTable } from "@/lib/api";
import { useCommercialProgressiveDashboard } from "@/hooks/useCommercialProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import CommercialFiltersPanel from "@/components/commercial/CommercialFiltersPanel";
import FunnelFlipCardGrid from "@/components/commercial/FunnelFlipCardGrid";
import SalesRankingBoard from "@/components/commercial/SalesRankingBoard";
import LazyCommercialTable from "@/components/commercial/LazyCommercialTable";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { dealsCreatedComboOption, prospectingProbabilityBarOption } from "@/components/commercial/charts/options";
import FinanceMetricCard, {
  formatUsd,
  FinanceMetricCardRow,
} from "@/components/finance/FinanceMetricCard";
import { formatDecimal, formatNumber } from "@/lib/kpiFormat";
import { commercialFreqLabelKey } from "@/lib/commercialFilterLabels";
import type { CommercialFilterState, CommercialTableKey, FreqCode } from "@/types/commercial";

const PROSPECTING_FREQ: FreqCode[] = ["D", "W", "M"];
const WON_GREEN = "#34D399";

export default function CommercialDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();

  const {
    meta,
    filters,
    appliedFilters,
    data,
    loading,
    refreshing,
    phase,
    error,
    handleFilterChange,
    refresh,
    refreshZone,
    zoneTimestamps,
    zoneRefreshing,
    dataUpdatedAt,
  } = useCommercialProgressiveDashboard(isAuthenticated, !authLoading);

  const fetchTablePage = useCallback(
    (
      f: CommercialFilterState,
      table: CommercialTableKey,
      page: number,
      pageSize: number,
      signal: AbortSignal,
    ) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetCommercialTable(null, f, table, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const openChartOption = useMemo(
    () =>
      data?.openDealsCreated?.periods.length
        ? dealsCreatedComboOption(data.openDealsCreated, t("commercial.dealsCreatedOpen"))
        : null,
    [data?.openDealsCreated, t],
  );

  const closedChartOption = useMemo(
    () =>
      data?.closedDealsCreated?.periods.length
        ? dealsCreatedComboOption(data.closedDealsCreated, t("commercial.dealsCreatedClosed"))
        : null,
    [data?.closedDealsCreated, t],
  );

  const prospectingChartOption = useMemo(
    () =>
      data?.prospectingByDate?.periods.length
        ? prospectingProbabilityBarOption(data.prospectingByDate)
        : null,
    [data?.prospectingByDate],
  );

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";
  const summary = data?.summaryDeals;
  const prospectingFreq: FreqCode = PROSPECTING_FREQ.includes(
    (filters.prospectingFreq ?? "D") as FreqCode,
  )
    ? ((filters.prospectingFreq ?? "D") as FreqCode)
    : "D";

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  if (loading && !data) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="glass-card p-6 text-center">
        <p className="text-red-300">{error}</p>
        <button type="button" onClick={() => refresh()} className="btn-primary mt-4 text-sm">
          {t("commercial.retry")}
        </button>
      </div>
    );
  }

  const contentOpacity = refreshing ? "opacity-[0.85] transition-opacity" : "opacity-100 transition-opacity";
  const filtersUpdatedAt = dataUpdatedAt || zoneTimestamps.summary || null;

  return (
    <div className="relative">
      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label={t("commercial.recalculating")} />
      )}

      <CommercialFiltersPanel
        meta={meta}
        filters={filters}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={refreshing}
        updatedAt={filtersUpdatedAt}
      />

      {data?.empty && (
        <div className="glass-card mb-6 p-6 text-quick-gray-light">
          <p>{data.message ?? t("commercial.emptyData")}</p>
        </div>
      )}

      {!data?.empty && (
        <div className={contentOpacity}>
          <KpiSectionTitle
            title={t("commercial.summaryDeals")}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
            updatedAt={zoneTimestamps.summary}
          />
          <FinanceMetricCardRow>
            <FinanceMetricCard
              title={t("commercial.summaryDealCount")}
              value={formatNumber(summary?.dealCount ?? 0)}
              accentColor="#FDD402"
            />
            <FinanceMetricCard
              title={t("commercial.summaryDealValue")}
              value={formatUsd(summary?.totalAmount ?? 0)}
              accentColor={WON_GREEN}
            />
            <FinanceMetricCard
              title={t("commercial.summaryAvgWonDays")}
              value={
                summary?.avgWonDays != null
                  ? `${formatDecimal(summary.avgWonDays, 1)} ${t("commercial.summaryAvgWonDaysUnit")}`
                  : "—"
              }
              accentColor={WON_GREEN}
            />
          </FinanceMetricCardRow>

          <KpiSectionTitle
            title={t("commercial.openOperation")}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
            updatedAt={zoneTimestamps.summary}
          />
          <FunnelFlipCardGrid cards={data?.openFunnelCards ?? []} />

          <SectionTitle>{t("commercial.businessProspecting")}</SectionTitle>
          <p className="mb-3 text-xs text-quick-gray-light">
            {t("commercial.businessProspectingHint")}
          </p>
          <FunnelFlipCardGrid cards={data?.prospectingCards ?? []} />
          {chartsReady && (
            <div className="mb-6">
              <ChartCard
                title={t("commercial.prospectingChart")}
                subtitle={t("commercial.prospectingChartSubtitle")}
                exportFilename="commercial-prospecting-by-probability"
                headerExtra={
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
                      {t("commercial.temporalView")}
                    </span>
                    {PROSPECTING_FREQ.map((freq) => (
                      <button
                        key={`prospecting-${freq}`}
                        type="button"
                        onClick={() => handleFilterChange({ prospectingFreq: freq })}
                        className={`rounded-md px-2.5 py-1 text-[10px] font-semibold uppercase transition ${
                          prospectingFreq === freq
                            ? "bg-quick-yellow text-quick-black"
                            : "border border-white/10 text-quick-gray-light hover:bg-white/5"
                        }`}
                      >
                        {t(`commercial.${commercialFreqLabelKey(freq)}`)}
                      </button>
                    ))}
                  </div>
                }
              >
                {prospectingChartOption ? (
                  <LazyEChart option={prospectingChartOption} height={360} skeletonVariant="bar" />
                ) : (
                  <p className="py-8 text-center text-sm text-quick-gray-light">
                    {t("commercial.noChartData")}
                  </p>
                )}
              </ChartCard>
            </div>
          )}

          <SectionTitle>{t("commercial.rankingOpen")}</SectionTitle>
          <SalesRankingBoard
            rows={data?.openRanking ?? []}
            dealsLabel={t("commercial.openDeals")}
            emptyMessage={t("commercial.noOpenDeals")}
          />
          <SectionTitle>{t("commercial.priorityWork")}</SectionTitle>
          <LazyCommercialTable
            title={t("commercial.priorityWork")}
            totalRows={data?.priorityWorkMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="priority_work"
            fetchPage={fetchTablePage}
          />
          <SectionTitle>{t("commercial.businessLineOpen")}</SectionTitle>
          <LazyCommercialTable
            title={t("commercial.businessLineOpen")}
            totalRows={data?.businessLineOpenMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="business_line_open"
            fetchPage={fetchTablePage}
          />

          {chartsReady && (
            <ChartCard
              title={t("commercial.dealsCreatedOpen")}
              exportFilename="commercial-deals-created-open"
            >
              {openChartOption ? (
                <LazyEChart option={openChartOption} height={380} skeletonVariant="combo" />
              ) : (
                <p className="py-8 text-center text-sm text-quick-gray-light">{t("commercial.noChartData")}</p>
              )}
            </ChartCard>
          )}

          <LazyCommercialTable
            title={t("commercial.openDetail")}
            totalRows={data?.openDetailMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="open_detail"
            fetchPage={fetchTablePage}
          />

          <hr className="my-10 border-quick-yellow/20" />

          <KpiSectionTitle
            title={t("commercial.closedDeals")}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
          />
          {data?.closedPoolWarning && (
            <p className="mb-4 text-sm text-amber-300">{t("commercial.closedPoolWarning")}</p>
          )}
          <FunnelFlipCardGrid cards={data?.closedFunnelCards ?? []} />
          <SectionTitle>{t("commercial.rankingClosed")}</SectionTitle>
          <SalesRankingBoard
            rows={data?.closedRanking ?? []}
            dealsLabel={t("commercial.closedDealsLabel")}
            emptyMessage={t("commercial.noClosedDeals")}
          />
          <SectionTitle>{t("commercial.wonAccounts")}</SectionTitle>
          <LazyCommercialTable
            title={t("commercial.wonAccounts")}
            totalRows={data?.wonAccountsMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="won_accounts"
            fetchPage={fetchTablePage}
          />
          <SectionTitle>{t("commercial.lostAccounts")}</SectionTitle>
          <LazyCommercialTable
            title={t("commercial.lostAccounts")}
            totalRows={data?.lostAccountsMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="lost_accounts"
            fetchPage={fetchTablePage}
          />
          <SectionTitle>{t("commercial.businessLineClosed")}</SectionTitle>
          <LazyCommercialTable
            title={t("commercial.businessLineClosed")}
            totalRows={data?.businessLineClosedMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="business_line_closed"
            fetchPage={fetchTablePage}
          />

          {chartsReady && (
            <ChartCard
              title={t("commercial.dealsCreatedClosed")}
              exportFilename="commercial-deals-created-closed"
            >
              {closedChartOption ? (
                <LazyEChart option={closedChartOption} height={380} skeletonVariant="combo" />
              ) : (
                <p className="py-8 text-center text-sm text-quick-gray-light">{t("commercial.noChartData")}</p>
              )}
            </ChartCard>
          )}

          <LazyCommercialTable
            title={t("commercial.closedDetail")}
            totalRows={data?.closedDetailMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="closed_detail"
            fetchPage={fetchTablePage}
          />
        </div>
      )}
    </div>
  );
}
