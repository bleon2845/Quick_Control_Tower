"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { apiGetCommercialTable } from "@/lib/api";
import { useCommercialProgressiveDashboard } from "@/features/commercial/hooks/useCommercialProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { dealsCreatedComboOption } from "@/features/commercial/charts/options";
import CommercialFiltersPanel from "@/features/commercial/components/CommercialFiltersPanel";
import FunnelFlipCardGrid from "@/features/commercial/components/FunnelFlipCardGrid";
import PipelineByCommercialSection from "@/features/commercial/components/PipelineByCommercialSection";
import CommercialActivitySection from "@/features/commercial/components/CommercialActivitySection";
import MonthlyManagementSection from "@/features/commercial/components/MonthlyManagementSection";
import PriorityWorkTablePanel from "@/features/commercial/components/PriorityWorkTablePanel";
import BusinessLineCombinedPanel from "@/features/commercial/components/BusinessLineCombinedPanel";
import WonVsInvoicedTablePanel from "@/features/commercial/components/WonVsInvoicedTablePanel";
import { CommercialChartPanel } from "@/features/commercial/components/CommercialChart";
import { CommercialMetricCard, CommercialMetricRow } from "@/features/commercial/components/CommercialMetricCard";
import { formatDecimal, formatNumber } from "@/lib/kpiFormat";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { Button } from "@/shared/ui/button";
import { PageHeader } from "@/shared/ui/page-header";
import { RefreshIndicator } from "@/shared/ui/refresh-indicator";
import { SectionTitle } from "@/shared/ui/section-title";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";
import type { CommercialFilterState, CommercialTableKey } from "@/types/commercial";

const WON_GREEN = "#34D399";

function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

export default function CommercialDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t, locale } = useTranslation();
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
            {
              teamCompliance: t("commercial.teamCompliance"),
              avgRepCompliance: t("commercial.avgRepCompliance"),
            },
          )
        : null,
    [data?.openDealsCreated, dealsCreatedMode, t],
  );

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";
  const summary = data?.summaryDeals;
  const dataAsOf = formatLastSyncDateTime(
    zoneTimestamps.summary ? new Date(zoneTimestamps.summary).toISOString() : meta?.lastSync?.finishedAt,
    locale,
  );

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("commercial.title")}
        subtitle={t("commercial.subtitle")}
        dataAsOfLabel={t("commercial.lastSync")}
        dataAsOf={dataAsOf || undefined}
        actions={
          <Button variant="secondary" busy={refreshing} onClick={() => refresh()}>
            {t("commercial.refresh")}
          </Button>
        }
      />

      {loading && !data ? <BlockSkeleton /> : null}

      {error && !data ? (
        <ErrorState title={t("commercial.retry")} detail={error} retryLabel={t("commercial.retry")} onRetry={() => refresh()} />
      ) : null}

      {data ? (
        <div className={refreshing ? "opacity-[0.85] transition-opacity" : "opacity-100 transition-opacity"}>
          {(refreshing || (loading && data)) && <RefreshIndicator phase={phase} label={t("commercial.recalculating")} />}

          <CommercialFiltersPanel
            meta={meta}
            filters={filters}
            onChange={handleFilterChange}
            onRefresh={refresh}
            loading={refreshing}
          />

          {data.empty ? (
            <div className="mb-6 rounded-xl border border-cabina-b1 bg-cabina-s1 p-6 text-cabina-t2">
              <p>{data.message ?? t("commercial.emptyData")}</p>
            </div>
          ) : (
            <>
              <SectionTitle
                title={t("commercial.summaryDeals")}
                actions={
                  <ZoneButton
                    label={t("commercial.refresh")}
                    busy={zoneRefreshing === "summary"}
                    onClick={() => refreshZone("summary")}
                  />
                }
              />
              <CommercialMetricRow>
                <CommercialMetricCard
                  title={t("commercial.summaryDealCount")}
                  value={formatNumber(summary?.dealCount ?? 0)}
                  accentColor="#FDD402"
                />
                <CommercialMetricCard
                  title={t("commercial.summaryDealValue")}
                  value={formatUsd(summary?.totalAmount ?? 0)}
                  accentColor={WON_GREEN}
                />
                <CommercialMetricCard
                  title={t("commercial.summaryAvgWonDays")}
                  value={
                    summary?.avgWonDays != null
                      ? `${formatDecimal(summary.avgWonDays, 1)} ${t("commercial.summaryAvgWonDaysUnit")}`
                      : "—"
                  }
                  accentColor={WON_GREEN}
                />
              </CommercialMetricRow>

              <SectionTitle
                title={t("commercial.openOperation")}
                actions={
                  <ZoneButton
                    label={t("commercial.refresh")}
                    busy={zoneRefreshing === "summary"}
                    onClick={() => refreshZone("summary")}
                  />
                }
              />
              <FunnelFlipCardGrid cards={data.openFunnelCards ?? []} className="mb-2" />

              <SectionTitle title={t("commercial.businessProspecting")} />
              <FunnelFlipCardGrid cards={data.prospectingCards ?? []} colorByProbability />

              {chartsReady ? (
                <div className="mb-6">
                  <CommercialChartPanel
                    title={t("commercial.dealsCreatedOpen")}
                    subtitle={t("commercial.dealsCreatedSubtitle")}
                    option={openChartOption}
                    height={380}
                    exportFilename="commercial-deals-monthly"
                    emptyMessage={t("commercial.noChartData")}
                    label={t("commercial.dealsCreatedOpen")}
                    extra={
                      <div className="flex items-center gap-1">
                        {(["summary", "detail"] as const).map((mode) => (
                          <button
                            key={mode}
                            type="button"
                            onClick={() => setDealsCreatedMode(mode)}
                            className={`h-8 rounded-lg px-3 text-[12px] font-medium ${
                              dealsCreatedMode === mode
                                ? "bg-cabina-t1 text-th-tx"
                                : "border border-cabina-b2 text-cabina-t2"
                            }`}
                          >
                            {mode === "summary" ? t("commercial.dealsCreatedSummary") : t("commercial.dealsCreatedDetail")}
                          </button>
                        ))}
                      </div>
                    }
                  />
                </div>
              ) : null}

              <PipelineByCommercialSection data={data.pipelineByCommercial} />
              <CommercialActivitySection data={data.commercialActivity} />
              {chartsReady ? <MonthlyManagementSection data={data.monthlyManagement} /> : null}
              <BusinessLineCombinedPanel
                filters={appliedFilters}
                openTotalRows={data.businessLineOpenMeta?.totalRows ?? 0}
                closedTotalRows={data.businessLineClosedMeta?.totalRows ?? 0}
                fetchPage={fetchTablePage}
              />
              <PriorityWorkTablePanel
                filters={appliedFilters}
                totalRows={data.priorityWorkMeta?.totalRows ?? 0}
                fetchPage={fetchTablePage}
              />
              <WonVsInvoicedTablePanel rows={data.wonVsInvoiced ?? []} />
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}

function ZoneButton({ label, busy, onClick }: { label: string; busy: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      className="h-7 rounded-lg border border-cabina-b2 bg-cabina-s1 px-2.5 text-[12px] font-medium text-cabina-t1 disabled:opacity-60"
    >
      {label}
    </button>
  );
}
