"use client";

import { useCallback, useMemo, useState } from "react";
import {
  apiGetOutboundDetail,
  apiGetOutboundTable,
  apiInvalidateKpiCache,
} from "@/lib/api";
import { formatDecimal, formatNumber, formatPct } from "@/lib/kpiFormat";
import {
  defaultKpiFilters,
  useKpiProgressiveDashboard,
} from "@/hooks/useKpiProgressiveDashboard";
import KpiModuleFrame from "@/components/platform/KpiModuleFrame";
import KpiFiltersBar from "@/components/kpi/KpiFiltersPanel";
import KpiCard, { HelpPanel, KpiGrid, SectionTitle } from "@/components/kpi/KpiCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import LazyDetailTable from "@/components/kpi/LazyDetailTable";
import LazyLateTable from "@/components/kpi/LazyLateTable";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import {
  channelPieOption,
  monthlyDespatchedOption,
  top10BarOption,
  volumeTrendOption,
  weekdayBarOption,
} from "@/components/kpi/charts/options";
import { useAuth } from "@/context/AuthContext";
import ValueStreamMap from "@/components/kpi/ValueStreamMap";
import type { KpiFilterState, KpiSummary, OutboundDashboard, SummaryDelta } from "@/types/kpi";

type ChartSection = "monthly" | "distribution" | "volumeTrends" | "weekday" | "rankings";
type VolumeMetric = "units" | "orders" | "lines";

const CHART_SECTIONS: { key: ChartSection; label: string }[] = [
  { key: "monthly", label: "Monthly" },
  { key: "distribution", label: "Channel & Volume" },
  { key: "volumeTrends", label: "Volume Trends" },
  { key: "weekday", label: "Weekday" },
  { key: "rankings", label: "Top 10" },
];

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
  const [chartSection, setChartSection] = useState<ChartSection>("monthly");
  const [volumeMetric, setVolumeMetric] = useState<VolumeMetric>("units");

  const initialFilters = useMemo(
    () => defaultKpiFilters(user?.clientShortname),
    [user?.clientShortname],
  );

  const mergePayload = useCallback(
    (acc: Partial<OutboundDashboard>, event: string, payload: unknown) =>
      mergeOutboundPayload(acc, event, payload),
    [],
  );

  const invalidateCache = useCallback(async () => {
    if (isAuthenticated) await apiInvalidateKpiCache(null, "outbound");
  }, [isAuthenticated]);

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
    refreshZone,
    zoneTimestamps,
    zoneRefreshing,
    dataUpdatedAt,
  } = useKpiProgressiveDashboard<OutboundDashboard>({
      authenticated: isAuthenticated,
      authReady: !authLoading,
      initialFilters,
      dataset: "outbound",
      mergePayload,
      onInvalidateCache: invalidateCache,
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
  const topPosOption = useMemo(
    () => (data?.top10Pos ? top10BarOption(data.top10Pos) : null),
    [data?.top10Pos],
  );

  const emptyHint =
    appliedFilters.client !== "All"
      ? `Try widening month or period filters for ${appliedFilters.client}.`
      : "Try selecting a different year or month.";

  return (
    <KpiModuleFrame titleKey="kpi.outbound.title" subtitleKey="kpi.outbound.subtitle">
      <KpiFiltersBar
        filters={filters}
        meta={data?.meta}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={loading || refreshing}
        updatedAt={dataUpdatedAt || zoneTimestamps.summary}
      />

      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label="Recalculating outbound KPIs…" />
      )}

      {loading && !data && (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      )}

      {error && <div className="glass-card mb-4 border-red-400/30 p-4 text-red-300">{error}</div>}

      {data?.empty && (
        <div className="glass-card p-6 text-quick-gray-light">
          {data.message ?? "No outbound analytics data available."}
        </div>
      )}

      {data && !data.empty && summary && (
        <div
          key={`${appliedFilters.year}-${appliedFilters.month}-${appliedFilters.period}-${appliedFilters.client}`}
          className="transition-opacity duration-300 ease-out"
          style={{ opacity: refreshing ? 0.85 : 1 }}
        >
          <KpiSectionTitle
            title="Orders Compliance"
            updatedAt={zoneTimestamps.summary}
            onRefresh={() => refreshZone("summary")}
            refreshing={zoneRefreshing === "summary"}
          />
          <KpiGrid cols={isLanders ? 5 : 3}>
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
              value={formatPct(summary.on_time_pct)}
              sublabel={`${formatNumber(summary.on_time_orders)} / ${formatNumber(summary.total_orders)}`}
              accent="green"
              delta={summaryDelta(summaryDeltas, "on_time_pct")}
              deltaDrivesAccent
            />
            <KpiCard
              label="Late"
              value={formatPct(summary.late_pct)}
              sublabel={`${formatNumber(summary.late_orders)} / ${formatNumber(summary.total_orders)}`}
              accent="red"
              delta={summaryDelta(summaryDeltas, "late_pct")}
              deltaDrivesAccent
            />
            {isLanders && (
              <>
                <KpiCard
                  label="Cutoff On Time"
                  value={formatPct(summary.cutoff_on_time_pct)}
                  sublabel={`${formatNumber(summary.cutoff_on_time_orders)} orders`}
                  accent="green"
                  delta={summaryDelta(summaryDeltas, "cutoff_on_time_pct")}
                  deltaDrivesAccent
                />
                <KpiCard
                  label="Cutoff Late"
                  value={formatPct(summary.cutoff_late_pct)}
                  sublabel={`${formatNumber(summary.cutoff_late_orders)} orders`}
                  accent="red"
                  delta={summaryDelta(summaryDeltas, "cutoff_late_pct")}
                  deltaDrivesAccent
                />
              </>
            )}
          </KpiGrid>

          {data.measurementHelp?.map((h) => (
            <HelpPanel key={h.title} title={h.title} body={h.body} />
          ))}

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
            <>
              <KpiSectionTitle
                title="Analytics Charts"
                updatedAt={zoneTimestamps.charts}
                onRefresh={() => refreshZone("charts")}
                refreshing={zoneRefreshing === "charts"}
              />
              <div className="mb-4 flex flex-wrap gap-2">
                {CHART_SECTIONS.map(({ key, label }) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setChartSection(key)}
                    className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
                      chartSection === key
                        ? "bg-quick-yellow text-quick-black"
                        : "border border-white/10 text-quick-gray-light hover:bg-white/5"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {chartSection === "monthly" && (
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
                            ? "bg-quick-yellow text-quick-black"
                            : "border border-white/10 text-quick-gray-light"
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

              {chartSection === "rankings" && (
                <div className="grid gap-4">
                  {isLanders && (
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
                  )}
                  <ChartCard
                    title="Top 10 Points of Sale"
                    height={360}
                    exportFilename="outbound-top-pos"
                    empty={!topPosOption}
                    emptyMessage="No points of sale ranking for selected filters."
                    emptyHint={emptyHint}
                    onResetFilters={resetFilters}
                  >
                    {topPosOption && (
                      <LazyEChart option={topPosOption} height={360} skeletonVariant="bar" />
                    )}
                  </ChartCard>
                  {!isLanders && (
                    <p className="text-xs text-quick-gray-light">
                      Top 10 Clients appears when the client filter is LANDERS.
                    </p>
                  )}
                </div>
              )}
            </>
          )}

          {(data.lateOnTimeMeta?.totalRows ?? 0) > 0 && (
            <>
              <SectionTitle>Late On-Time Orders</SectionTitle>
              <LazyLateTable
                title="Late On-Time Orders"
                downloadFilename="late_ontime_orders.csv"
                totalRows={data.lateOnTimeMeta!.totalRows}
                filters={appliedFilters}
                fetchPage={fetchLateOnTimePage}
              />
            </>
          )}

          {isLanders && (data.lateCutoffMeta?.totalRows ?? 0) > 0 && (
            <>
              <SectionTitle>Late Cutoff Orders</SectionTitle>
              <LazyLateTable
                title="Late Cutoff Orders"
                downloadFilename="late_cutoff_orders.csv"
                totalRows={data.lateCutoffMeta!.totalRows}
                filters={appliedFilters}
                fetchPage={fetchLateCutoffPage}
              />
            </>
          )}

          {data.detailTableMeta && data.detailTableMeta.totalRows > 0 && (
            <>
              <SectionTitle>Orders Detail</SectionTitle>
              <LazyDetailTable
                title="Orders Detail"
                downloadFilename="orders_detail_report.csv"
                totalRows={data.detailTableMeta.totalRows}
                filters={appliedFilters}
                fetchPage={fetchDetailPage}
              />
            </>
          )}
        </div>
      )}
    </KpiModuleFrame>
  );
}
