"use client";

import { useCallback, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  apiGetOutboundDetail,
  apiGetOutboundMeta,
  apiGetOutboundTable,
} from "@/features/customer-kpi/api";
import {
  formatDecimal,
  formatNumber,
  formatPct,
  inFullComplianceAccent,
  lateComplianceAccent,
} from "@/lib/kpiFormat";
import {
  defaultOutboundKpiFilters,
  useKpiProgressiveDashboard,
} from "@/features/customer-kpi/hooks/useKpiProgressiveDashboard";
import KpiModuleFrame from "@/features/customer-kpi/components/KpiModuleFrame";
import KpiFiltersBar from "@/features/customer-kpi/components/KpiFiltersPanel";
import KpiCard, { KpiGrid, SectionTitle } from "@/features/customer-kpi/components/KpiCard";
import KpiCalculationHelp from "@/features/customer-kpi/components/KpiCalculationHelp";
import { ChartCard } from "@/features/customer-kpi/charts/ChartCard";
import LazyEChart from "@/features/customer-kpi/charts/LazyEChart";
import LazyDetailTable from "@/features/customer-kpi/components/LazyDetailTable";
import LazyLateTable from "@/features/customer-kpi/components/LazyLateTable";
import InFullAnalysisSection from "@/features/customer-kpi/components/InFullAnalysisSection";
import { RefreshIndicator as KpiRefreshIndicator } from "@/shared/ui/refresh-indicator";
import KpiSectionTitle from "@/features/customer-kpi/components/KpiSectionTitle";
import {
  channelPieOption,
  monthlyDespatchedOption,
  top10BarOption,
  volumeTrendOption,
  weekdayBarOption,
} from "@/features/customer-kpi/charts/options";
import { useAuth } from "@/context/AuthContext";
import { KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { BlockSkeleton } from "@/shared/ui/state-message";
import { useTranslation } from "@/i18n/LanguageProvider";
import ValueStreamMap from "@/features/customer-kpi/components/ValueStreamMap";
import type { KpiFilterState, KpiSummary, OutboundDashboard, SummaryDelta } from "@/types/kpi";

type ChartSection = "monthly" | "distribution" | "volumeTrends" | "weekday" | "volumePallets" | "rankings";
type VolumeMetric = "units" | "orders" | "lines";
type PalletGranularity = "monthly" | "daily";

const CHART_SECTIONS: { key: ChartSection; label: string }[] = [
  { key: "monthly", label: "Monthly" },
  { key: "distribution", label: "Channel & Volume" },
  { key: "volumeTrends", label: "Volume Trends" },
  { key: "weekday", label: "Weekday" },
  { key: "volumePallets", label: "Volume Pallets" },
  { key: "rankings", label: "Top 10" },
];

function complianceAccent(tone: "green" | "yellow" | "red"): "green" | "warn" | "red" {
  return tone === "yellow" ? "warn" : tone;
}

function summaryDelta(
  deltas: OutboundDashboard["summaryDeltas"] | undefined,
  key: keyof KpiSummary,
): SummaryDelta | undefined {
  return deltas?.[key];
}

function mergeOutboundPayload(
  acc: Partial<OutboundDashboard>,
  event: string,
  payload: unknown,
): Partial<OutboundDashboard> {
  const p = payload as Record<string, unknown>;
  if (event === "summary") return { ...acc, ...(p as Partial<OutboundDashboard>) };
  if (event === "charts") return { ...acc, ...(p as Partial<OutboundDashboard>) };
  if (event === "tables_meta") {
    return {
      ...acc,
      lateOnTimeMeta: p.lateOnTimeMeta as OutboundDashboard["lateOnTimeMeta"],
      lateCutoffMeta: p.lateCutoffMeta as OutboundDashboard["lateCutoffMeta"],
    };
  }
  return acc;
}

export default function OutboundDashboardView() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const { t } = useTranslation();
  const [chartSection, setChartSection] = useState<ChartSection>("monthly");
  const [volumeMetric, setVolumeMetric] = useState<VolumeMetric>("units");
  const [palletGranularity, setPalletGranularity] = useState<PalletGranularity>("daily");

  const initialFilters = useMemo(
    () => defaultOutboundKpiFilters(user?.clientShortname),
    [user?.clientShortname],
  );

  const mergePayload = useCallback(
    (acc: Partial<OutboundDashboard>, event: string, payload: unknown) =>
      mergeOutboundPayload(acc, event, payload),
    [],
  );

  const metaQuery = useQuery({
    queryKey: ["kpi", "outbound", "meta"],
    queryFn: () => apiGetOutboundMeta(),
    enabled: isAuthenticated && !authLoading,
    staleTime: 60_000,
  });

  const {
    filters,
    data,
    loading,
    refreshing,
    phase,
    error,
    handleFilterChange,
    refresh,
    appliedFilters,
    zoneTimestamps,
    dataUpdatedAt,
  } = useKpiProgressiveDashboard<OutboundDashboard>({
      authenticated: isAuthenticated,
      authReady: !authLoading,
      initialFilters,
      dataset: "outbound",
      mergePayload,
    });

  const resetFilters = useCallback(() => {
    handleFilterChange({ year: "All", month: "All", period: "All" });
  }, [handleFilterChange]);

  const fetchDetailPage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetOutboundDetail(null, f, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const fetchLateOnTimePage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetOutboundTable(null, f, "late_ontime", page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const fetchLateCutoffPage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetOutboundTable(null, f, "late_cutoff", page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const isLanders = appliedFilters.client.toUpperCase() === "LANDERS";
  const isBenecasa = appliedFilters.client.toUpperCase() === "BENECASA";
  const summary = data?.summary;
  const summaryDeltas = data?.summaryDeltas;
  const pm = data?.processMetrics;
  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";

  const monthlyOption = useMemo(
    () => (data?.monthlyDespatched ? monthlyDespatchedOption(data.monthlyDespatched) : null),
    [data?.monthlyDespatched],
  );
  const channelOption = useMemo(
    () => (data?.channelPie ? channelPieOption(data.channelPie) : null),
    [data?.channelPie],
  );
  const volumeOption = useMemo(() => {
    if (!data?.volumeTrends) return null;
    const map = {
      units: data.volumeTrends.units,
      orders: data.volumeTrends.orders,
      lines: data.volumeTrends.lines,
    };
    const label = volumeMetric.charAt(0).toUpperCase() + volumeMetric.slice(1);
    return volumeTrendOption(label, map[volumeMetric]);
  }, [data?.volumeTrends, volumeMetric]);
  const volumePalletsOption = useMemo(() => {
    if (!data?.volumePallets) return null;
    const series = data.volumePallets[palletGranularity];
    if (!series?.length) return null;
    return volumeTrendOption("Pallets", series, {
      yAxisName: "Pallets",
      rotateLabels: palletGranularity === "daily" && series.length > 14,
    });
  }, [data?.volumePallets, palletGranularity]);
  const createdWeekdayOption = useMemo(
    () => (data?.weekday ? weekdayBarOption(data.weekday.created) : null),
    [data?.weekday],
  );
  const despatchedWeekdayOption = useMemo(
    () => (data?.weekday ? weekdayBarOption(data.weekday.despatched) : null),
    [data?.weekday],
  );
  const topClientsOption = useMemo(
    () => (data?.top10Clients ? top10BarOption(data.top10Clients) : null),
    [data?.top10Clients],
  );

  const visibleChartSections = useMemo(
    () =>
      CHART_SECTIONS.filter((s) => {
        if (s.key === "rankings") return isLanders;
        if (s.key === "volumePallets") return isBenecasa;
        return true;
      }),
    [isLanders, isBenecasa],
  );
  const activeChartSection =
    (chartSection === "rankings" && !isLanders) ||
    (chartSection === "volumePallets" && !isBenecasa)
      ? "monthly"
      : chartSection;

  const emptyHint =
    appliedFilters.client !== "All"
      ? `Try widening month or year for ${appliedFilters.client}.`
      : "Try selecting a different year or month.";

  return (
    <KpiModuleFrame
      titleKey="kpi.outbound.title"
      subtitleKey="kpi.outbound.subtitle"
      dataAsOf={dataUpdatedAt || zoneTimestamps.summary ? new Date(dataUpdatedAt || zoneTimestamps.summary || 0).toLocaleString() : null}
    >
      <KpiFiltersBar
        filters={filters}
        meta={data?.meta ?? metaQuery.data}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={loading || refreshing}
        updatedAt={dataUpdatedAt || zoneTimestamps.summary}
      />

      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label="Recalculating outbound KPIs…" />
      )}

      {loading && !data && (
        <div className="space-y-3" aria-hidden>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCardSkeleton />
            <KpiCardSkeleton />
            <KpiCardSkeleton />
            <KpiCardSkeleton />
          </div>
          <BlockSkeleton />
        </div>
      )}

      {error && <div className="mb-4 rounded-[6px] border border-cabina-neg bg-cabina-neg/10 p-4 text-sm text-cabina-neg">{error}</div>}

      {data?.empty && (
        <div className="rounded-[6px] border border-cabina-b1 bg-cabina-s1 p-6 text-cabina-t2">
          {data.message ?? "No outbound analytics data available."}
        </div>
      )}

      {data && !data.empty && summary && (
        <div
          key={`${appliedFilters.year}-${appliedFilters.month}-${appliedFilters.period}-${appliedFilters.client}`}
          className="transition-opacity duration-300 ease-out"
          style={{ opacity: refreshing ? 0.85 : 1 }}
        >
          <KpiCalculationHelp items={data.measurementHelp} includeInFull />

          <KpiSectionTitle
            title="Orders Compliance"
            updatedAt={zoneTimestamps.summary}
            onRefresh={refresh}
          />
          <KpiGrid singleLine>
            <KpiCard
              highlighted
              label="On Time"
              badge="Net"
              value={formatPct(summary.on_time_net_pct ?? summary.on_time_pct)}
              sublabel={`${formatNumber(summary.on_time_net_orders ?? summary.on_time_orders)} / ${formatNumber(summary.total_orders)}`}
              accent={complianceAccent(inFullComplianceAccent(summary.on_time_net_pct ?? summary.on_time_pct))}
              delta={summaryDelta(summaryDeltas, "on_time_net_pct")}
            />
            <KpiCard
              label="In Full"
              badge="Net"
              value={formatPct(summary.in_full_net_pct ?? summary.in_full_pct)}
              sublabel={`${formatNumber(summary.in_full_net_orders ?? summary.in_full_orders)} / ${formatNumber(summary.total_orders)}`}
              accent={complianceAccent(inFullComplianceAccent(summary.in_full_net_pct ?? summary.in_full_pct))}
              delta={summaryDelta(summaryDeltas, "in_full_net_pct")}
            />
            <KpiCard
              label="Late"
              badge="Net"
              value={formatPct(summary.late_net_pct ?? summary.late_pct)}
              sublabel={`${formatNumber(summary.late_net_orders ?? summary.late_orders)} / ${formatNumber(summary.total_orders)}`}
              accent={complianceAccent(lateComplianceAccent(summary.late_net_pct ?? summary.late_pct))}
              delta={summaryDelta(summaryDeltas, "late_net_pct")}
            />
            <KpiCard
              label="Total Orders"
              value={formatNumber(summary.total_orders)}
              accent="yellow"
              delta={summaryDelta(summaryDeltas, "total_orders")}
              deltaDrivesAccent
              reserveSublabelSpace
            />
            <KpiCard
              label="On Time"
              badge="Gross"
              value={formatPct(summary.on_time_pct)}
              sublabel={`${formatNumber(summary.on_time_orders)} / ${formatNumber(summary.total_orders)}`}
              accent="yellow"
              delta={summaryDelta(summaryDeltas, "on_time_pct")}
            />
            <KpiCard
              label="Late"
              badge="Gross"
              value={formatPct(summary.late_pct)}
              sublabel={`${formatNumber(summary.late_orders)} / ${formatNumber(summary.total_orders)}`}
              accent="yellow"
              delta={summaryDelta(summaryDeltas, "late_pct")}
            />
            <KpiCard
              label="In Full"
              badge="Gross"
              value={formatPct(summary.in_full_pct)}
              sublabel={`${formatNumber(summary.in_full_orders)} / ${formatNumber(summary.total_orders)}`}
              accent={complianceAccent(inFullComplianceAccent(summary.in_full_pct))}
              delta={summaryDelta(summaryDeltas, "in_full_pct")}
            />
            {isLanders ? (
              <KpiCard
                label="Cutoff On Time"
                value={formatPct(summary.cutoff_on_time_pct)}
                sublabel={`${formatNumber(summary.cutoff_on_time_orders)} orders`}
                accent="green"
                delta={summaryDelta(summaryDeltas, "cutoff_on_time_pct")}
                deltaDrivesAccent
              />
            ) : null}
            {isLanders ? (
              <KpiCard
                label="Cutoff Late"
                value={formatPct(summary.cutoff_late_pct)}
                sublabel={`${formatNumber(summary.cutoff_late_orders)} orders`}
                accent="red"
                delta={summaryDelta(summaryDeltas, "cutoff_late_pct")}
                deltaDrivesAccent
              />
            ) : null}
          </KpiGrid>

          <SectionTitle>Orders Lines &amp; Quantity</SectionTitle>
          <KpiGrid cols={4}>
            <KpiCard
              label="Total Lines"
              value={formatNumber(summary.total_lines)}
              delta={summaryDelta(summaryDeltas, "total_lines")}
              deltaDrivesAccent
            />
            <KpiCard
              label="Avg Lines / Order"
              value={formatDecimal(summary.avg_lines_per_order, 1)}
              delta={summaryDelta(summaryDeltas, "avg_lines_per_order")}
              deltaDrivesAccent
            />
            <KpiCard
              label="Total Quantity"
              value={formatNumber(summary.total_quantity)}
              delta={summaryDelta(summaryDeltas, "total_quantity")}
              deltaDrivesAccent
            />
            <KpiCard
              label="Avg Quantity / Order"
              value={formatDecimal(summary.avg_quantity_per_order, 1)}
              delta={summaryDelta(summaryDeltas, "avg_quantity_per_order")}
              deltaDrivesAccent
            />
          </KpiGrid>

          {pm && (
            <div className="relative z-0">
              <SectionTitle>Value Stream Map</SectionTitle>
              <ValueStreamMap metrics={pm} />
            </div>
          )}

          {chartsReady && (
            <div className="relative z-0 isolate overflow-hidden">
              <KpiSectionTitle
                title="Analytics Charts"
                updatedAt={zoneTimestamps.charts}
                onRefresh={refresh}
              />
              <div className="mb-4 flex flex-wrap gap-2">
                {visibleChartSections.map(({ key, label }) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setChartSection(key)}
                    className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
                      activeChartSection === key
                        ? "bg-cabina-y text-cabina-on-y"
                        : "border border-cabina-b1 bg-cabina-s1 text-cabina-t2 hover:border-cabina-t1"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {activeChartSection === "monthly" && (
                <ChartCard
                  title="Monthly Despatched Orders & On-Time %"
                  height={360}
                  exportFilename="outbound-monthly-despatched"
                  empty={!monthlyOption}
                  emptyMessage="No monthly despatch data for selected filters."
                  emptyHint={emptyHint}
                  onResetFilters={resetFilters}
                >
                  {monthlyOption && (
                    <LazyEChart
                      option={monthlyOption}
                      height={360}
                      dataPointCount={data?.monthlyDespatched?.length}
                      skeletonVariant="combo"
                    />
                  )}
                </ChartCard>
              )}

              {chartSection === "distribution" && (
                <ChartCard
                  title="Despatched Orders by Channel"
                  height={360}
                  exportFilename="outbound-channel-pie"
                  empty={!channelOption}
                  emptyMessage="No channel breakdown for selected filters."
                  emptyHint={emptyHint}
                  onResetFilters={resetFilters}
                >
                  {channelOption && (
                    <LazyEChart option={channelOption} height={360} skeletonVariant="pie" />
                  )}
                </ChartCard>
              )}

              {chartSection === "volumeTrends" && (
                <ChartCard
                  title="Outbound Volume Trends"
                  subtitle="Despatched volume by month"
                  height={360}
                  exportFilename="outbound-volume-trends"
                  empty={!volumeOption}
                  emptyMessage="No volume trend data for selected filters."
                  emptyHint={emptyHint}
                  onResetFilters={resetFilters}
                >
                  <div className="mb-3 flex gap-2">
                    {(["units", "orders", "lines"] as VolumeMetric[]).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setVolumeMetric(m)}
                        className={`rounded-md px-3 py-1 text-xs font-semibold uppercase ${
                          volumeMetric === m
                            ? "bg-cabina-y text-cabina-on-y"
                            : "border border-cabina-b1 bg-cabina-s1 text-cabina-t2"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                  {volumeOption && (
                    <LazyEChart
                      option={volumeOption}
                      height={320}
                      dataPointCount={data?.volumeTrends?.[volumeMetric]?.length}
                      skeletonVariant="bar"
                    />
                  )}
                </ChartCard>
              )}

              {chartSection === "weekday" && (
                <div className="grid gap-4 lg:grid-cols-2">
                  <ChartCard
                    title="Created by Weekday"
                    height={300}
                    exportFilename="outbound-created-weekday"
                    empty={!createdWeekdayOption}
                    emptyMessage="No weekday creation data."
                    emptyHint={emptyHint}
                    onResetFilters={resetFilters}
                  >
                    {createdWeekdayOption && (
                      <LazyEChart option={createdWeekdayOption} height={280} skeletonVariant="bar" />
                    )}
                  </ChartCard>
                  <ChartCard
                    title="Despatched by Weekday"
                    height={300}
                    exportFilename="outbound-despatched-weekday"
                    empty={!despatchedWeekdayOption}
                    emptyMessage="No weekday despatch data."
                    emptyHint={emptyHint}
                    onResetFilters={resetFilters}
                  >
                    {despatchedWeekdayOption && (
                      <LazyEChart option={despatchedWeekdayOption} height={280} skeletonVariant="bar" />
                    )}
                  </ChartCard>
                </div>
              )}

              {activeChartSection === "volumePallets" && (
                <ChartCard
                  title="Outbound Volume Pallets"
                  subtitle={
                    palletGranularity === "daily"
                      ? "Despatched pallets by day"
                      : "Despatched pallets by month"
                  }
                  height={360}
                  exportFilename="outbound-volume-pallets"
                  empty={!volumePalletsOption}
                  emptyMessage="No pallet volume data for selected filters."
                  emptyHint={emptyHint}
                  onResetFilters={resetFilters}
                >
                  <div className="mb-3 flex gap-2">
                    {(["daily", "monthly"] as PalletGranularity[]).map((grain) => (
                      <button
                        key={grain}
                        type="button"
                        onClick={() => setPalletGranularity(grain)}
                        className={`rounded-md px-3 py-1 text-xs font-semibold uppercase ${
                          palletGranularity === grain
                            ? "bg-cabina-y text-cabina-on-y"
                            : "border border-cabina-b1 bg-cabina-s1 text-cabina-t2"
                        }`}
                      >
                        {grain}
                      </button>
                    ))}
                  </div>
                  {volumePalletsOption && (
                    <LazyEChart
                      option={volumePalletsOption}
                      height={320}
                      dataPointCount={data?.volumePallets?.[palletGranularity]?.length}
                      skeletonVariant="bar"
                    />
                  )}
                </ChartCard>
              )}

              {activeChartSection === "rankings" && (
                <div className="grid gap-4">
                  <ChartCard
                    title="Top 10 Clients"
                    height={360}
                    exportFilename="outbound-top-clients"
                    empty={!topClientsOption}
                    emptyMessage="No client ranking for selected filters."
                    emptyHint={emptyHint}
                    onResetFilters={resetFilters}
                  >
                    {topClientsOption && (
                      <LazyEChart option={topClientsOption} height={360} skeletonVariant="bar" />
                    )}
                  </ChartCard>
                </div>
              )}
            </div>
          )}

          {chartsReady ? (
            <InFullAnalysisSection
              data={data.inFull}
              monthlyDespatched={data.monthlyDespatched}
              month={filters.month}
              onMonthChange={(value) => handleFilterChange({ month: value })}
            />
          ) : null}

          <div className="relative z-10">
          <KpiSectionTitle title={t("kpi.outbound.reports")} />
          {(data.lateOnTimeMeta?.totalRows ?? 0) > 0 && (
            <LazyLateTable
              title={t("kpi.outbound.lateOnTime")}
              downloadFilename="late_ontime_orders.csv"
              totalRows={data.lateOnTimeMeta!.totalRows}
              filters={appliedFilters}
              fetchPage={fetchLateOnTimePage}
            />
          )}

          {isLanders && (data.lateCutoffMeta?.totalRows ?? 0) > 0 && (
            <LazyLateTable
              title={t("kpi.outbound.lateCutoff")}
              downloadFilename="late_cutoff_orders.csv"
              totalRows={data.lateCutoffMeta!.totalRows}
              filters={appliedFilters}
              fetchPage={fetchLateCutoffPage}
            />
          )}

          {data.detailTableMeta && data.detailTableMeta.totalRows > 0 && (
            <LazyDetailTable
              title={t("kpi.outbound.ordersDetail")}
              downloadFilename="orders_detail_report.csv"
              totalRows={data.detailTableMeta.totalRows}
              filters={appliedFilters}
              fetchPage={fetchDetailPage}
            />
          )}
          </div>
        </div>
      )}
    </KpiModuleFrame>
  );
}
