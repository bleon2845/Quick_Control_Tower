"use client";

import { useCallback, useMemo } from "react";
import { useRouter } from "next/navigation";
import { apiGetCommercialTable } from "@/lib/api";
import { useCommercialProgressiveDashboard } from "@/hooks/useCommercialProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import CommercialFiltersPanel from "@/components/commercial/CommercialFiltersPanel";
import CommercialBlockFilters from "@/components/commercial/CommercialBlockFilters";
import FunnelFlipCardGrid from "@/components/commercial/FunnelFlipCardGrid";
import SalesRankingBoard from "@/components/commercial/SalesRankingBoard";
import LazyCommercialTable from "@/components/commercial/LazyCommercialTable";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionHeader from "@/components/kpi/KpiSectionHeader";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { dealsCreatedComboOption } from "@/components/commercial/charts/options";
import type { CommercialFilterState, CommercialTableKey } from "@/types/commercial";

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

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";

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

  const contentOpacity = refreshing ? "opacity-70 transition-opacity" : "opacity-100 transition-opacity";

  return (
    <div className="relative">
      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label={t("commercial.recalculating")} />
      )}

      <CommercialFiltersPanel
        meta={meta}
        onRefresh={refresh}
        loading={refreshing}
        updatedAt={dataUpdatedAt}
      />

      {data?.empty && (
        <div className="glass-card mb-6 p-6 text-quick-gray-light">
          <p>{data.message ?? t("commercial.emptyData")}</p>
        </div>
      )}

      {!data?.empty && (
        <div className={contentOpacity}>
          {/* Open Operation */}
          <KpiSectionHeader
            title={t("commercial.openOperation")}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
            updatedAt={zoneTimestamps.summary}
          />
          <CommercialBlockFilters
            meta={meta}
            block={filters.open}
            blockKey="open"
            embedded
            onChange={(next) => handleFilterChange({ open: { ...filters.open, ...next } })}
          />
          <FunnelFlipCardGrid cards={data?.openFunnelCards ?? []} />
          <KpiSectionHeader title={t("commercial.rankingOpen")} />
          <SalesRankingBoard
            rows={data?.openRanking ?? []}
            dealsLabel={t("commercial.openDeals")}
            emptyMessage={t("commercial.noOpenDeals")}
          />
          <KpiSectionHeader title={t("commercial.priorityWork")} />
          <LazyCommercialTable
            title={t("commercial.priorityWork")}
            totalRows={data?.priorityWorkMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="priority_work"
            fetchPage={fetchTablePage}
          />
          <KpiSectionHeader title={t("commercial.businessLineOpen")} />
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

          <hr className="my-10 border-white/10" />

          {/* Closed Deals */}
          <KpiSectionHeader
            title={t("commercial.closedDeals")}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
          />
          <CommercialBlockFilters
            meta={meta}
            block={filters.closed}
            blockKey="closed"
            embedded
            onChange={(next) => handleFilterChange({ closed: { ...filters.closed, ...next } })}
          />
          {data?.closedPoolWarning && (
            <p className="mb-4 text-sm text-amber-300">{t("commercial.closedPoolWarning")}</p>
          )}
          <FunnelFlipCardGrid cards={data?.closedFunnelCards ?? []} />
          <KpiSectionHeader title={t("commercial.rankingClosed")} />
          <SalesRankingBoard
            rows={data?.closedRanking ?? []}
            dealsLabel={t("commercial.closedDealsLabel")}
            emptyMessage={t("commercial.noClosedDeals")}
          />
          <KpiSectionHeader title={t("commercial.wonAccounts")} />
          <LazyCommercialTable
            title={t("commercial.wonAccounts")}
            totalRows={data?.wonAccountsMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="won_accounts"
            fetchPage={fetchTablePage}
          />
          <KpiSectionHeader title={t("commercial.lostAccounts")} />
          <LazyCommercialTable
            title={t("commercial.lostAccounts")}
            totalRows={data?.lostAccountsMeta?.totalRows ?? 0}
            filters={appliedFilters}
            table="lost_accounts"
            fetchPage={fetchTablePage}
          />
          <KpiSectionHeader title={t("commercial.businessLineClosed")} />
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
