"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { apiGetCommercialTable } from "@/lib/api";
import { useCommercialProgressiveDashboard } from "@/hooks/useCommercialProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import CommercialFiltersPanel from "@/components/commercial/CommercialFiltersPanel";
import FunnelFlipCardGrid from "@/components/commercial/FunnelFlipCardGrid";
import PipelineByCommercialSection from "@/components/commercial/PipelineByCommercialSection";
import CommercialActivitySection from "@/components/commercial/CommercialActivitySection";
import MonthlyManagementSection from "@/components/commercial/MonthlyManagementSection";
import PriorityWorkTablePanel from "@/components/commercial/PriorityWorkTablePanel";
import BusinessLineCombinedPanel from "@/components/commercial/BusinessLineCombinedPanel";
import WonVsInvoicedTablePanel from "@/components/commercial/WonVsInvoicedTablePanel";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { dealsCreatedComboOption } from "@/components/commercial/charts/options";
import FinanceMetricCard, {
  formatUsd,
  FinanceMetricCardRow,
} from "@/components/finance/FinanceMetricCard";
import { formatDecimal, formatNumber } from "@/lib/kpiFormat";
import type { CommercialFilterState, CommercialTableKey } from "@/types/commercial";

const WON_GREEN = "#34D399";

export default function CommercialDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [dealsCreatedMode, setDealsCreatedMode] = useState<"summary" | "detail">("summary");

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
        ? dealsCreatedComboOption(
            data.openDealsCreated,
            t("commercial.dealsCreatedOpen"),
            dealsCreatedMode,
          )
        : null,
    [data?.openDealsCreated, dealsCreatedMode, t],
  );

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";
  const summary = data?.summaryDeals;

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  if (loading && !data) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-ledger-ink border-t-transparent" />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-[6px] border border-ledger-neg bg-ledger-neg-bg p-6 text-center text-ledger-neg">
        <p className="text-ledger-neg">{error}</p>
        <button type="button" onClick={() => refresh()} className="btn-primary mt-4 text-sm">
          {t("commercial.retry")}
        </button>
      </div>
    );
  }

  const contentOpacity = refreshing ? "opacity-[0.85] transition-opacity" : "opacity-100 transition-opacity";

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
      />

      {data?.empty && (
        <div className="mb-6 rounded-[6px] border border-ledger-rule bg-ledger-surface p-6 text-ledger-ink-2">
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
          <FunnelFlipCardGrid cards={data?.openFunnelCards ?? []} className="mb-2" />

          <div className="-mt-2">
            <SectionTitle>{t("commercial.businessProspecting")}</SectionTitle>
          </div>
          <FunnelFlipCardGrid cards={data?.prospectingCards ?? []} colorByProbability />

          {chartsReady && (
            <div className="mb-6">
              <ChartCard
                title={t("commercial.dealsCreatedOpen")}
                subtitle={t("commercial.dealsCreatedSubtitle")}
                exportFilename="commercial-deals-monthly"
                headerExtra={
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(["summary", "detail"] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setDealsCreatedMode(mode)}
                        className={`rounded-md px-2.5 py-1 text-[10px] font-semibold uppercase transition ${
                          dealsCreatedMode === mode
                            ? "bg-ledger-ink text-[#F4F1E8]"
                            : "border border-white/10 text-quick-gray-light hover:bg-white/5"
                        }`}
                      >
                        {mode === "summary"
                          ? t("commercial.dealsCreatedSummary")
                          : t("commercial.dealsCreatedDetail")}
                      </button>
                    ))}
                  </div>
                }
              >
                {openChartOption ? (
                  <LazyEChart option={openChartOption} height={380} skeletonVariant="combo" />
                ) : (
                  <p className="py-8 text-center text-sm text-quick-gray-light">
                    {t("commercial.noChartData")}
                  </p>
                )}
              </ChartCard>
            </div>
          )}

          <PipelineByCommercialSection data={data?.pipelineByCommercial} />

          <CommercialActivitySection data={data?.commercialActivity} />

          {chartsReady && <MonthlyManagementSection data={data?.monthlyManagement} />}

          <PriorityWorkTablePanel
            filters={appliedFilters}
            totalRows={data?.priorityWorkMeta?.totalRows ?? 0}
            fetchPage={fetchTablePage}
          />

          <BusinessLineCombinedPanel
            filters={appliedFilters}
            openTotalRows={data?.businessLineOpenMeta?.totalRows ?? 0}
            closedTotalRows={data?.businessLineClosedMeta?.totalRows ?? 0}
            fetchPage={fetchTablePage}
          />

          <WonVsInvoicedTablePanel rows={data?.wonVsInvoiced ?? []} />
        </div>
      )}
    </div>
  );
}
