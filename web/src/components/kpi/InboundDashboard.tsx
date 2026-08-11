"use client";

import { memo, useCallback, useMemo, useState } from "react";
import {
  apiGetInboundDetail,
  apiGetInboundTable,
  apiInvalidateKpiCache,
} from "@/lib/api";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import {
  defaultKpiFilters,
  useKpiProgressiveDashboard,
} from "@/hooks/useKpiProgressiveDashboard";
import KpiModuleFrame from "@/components/platform/KpiModuleFrame";
import KpiFiltersBar from "@/components/kpi/KpiFiltersPanel";
import KpiCard, { HelpPanel, KpiGrid, SectionTitle } from "@/components/kpi/KpiCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyDetailTable from "@/components/kpi/LazyDetailTable";
import LazyLateTable from "@/components/kpi/LazyLateTable";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import { expectedReceivedOption, ordersOnTimeOption } from "@/components/kpi/charts/options";
import { useAuth } from "@/context/AuthContext";
import type { KpiZoneTimestamps } from "@/hooks/useKpiProgressiveDashboard";
import type { KpiZone } from "@/lib/kpiQueryKeys";
import type {
  InboundDashboard,
  InboundTabData,
  KpiFilterState,
  KpiSummary,
  SummaryDelta,
} from "@/types/kpi";

type TabKey = "total" | "normal" | "return";
type ChartSection = "monthly" | "volumeTrends";

const TAB_OPTIONS: { key: TabKey; label: string }[] = [
  { key: "total", label: "Total" },
  { key: "normal", label: "Normal" },
  { key: "return", label: "Return" },
];

const CHART_SECTIONS: { key: ChartSection; label: string }[] = [
  { key: "monthly", label: "Monthly" },
  { key: "volumeTrends", label: "Volume Trends" },
];

function summaryDelta(
  deltas: InboundTabData["summaryDeltas"] | undefined,
  key: keyof KpiSummary,
): SummaryDelta | undefined {
  return deltas?.[key];
}

function mergeInboundPayload(
  acc: Partial<InboundDashboard>,
  event: string,
  payload: unknown,
): Partial<InboundDashboard> {
  const p = payload as Record<string, unknown>;
  if (event === "summary") return { ...acc, ...(p as Partial<InboundDashboard>) };
  if (event === "charts") {
    const tab = p.tab as InboundTabData | undefined;
    return { ...acc, tabKey: p.tabKey as TabKey, tab };
  }
  if (event === "tables_meta") {
    return {
      ...acc,
      lateAsnsMeta: p.lateAsnsMeta as InboundDashboard["lateAsnsMeta"],
      topProductsMeta: p.topProductsMeta as InboundDashboard["topProductsMeta"],
    };
  }
  return acc;
}

export default function InboundDashboardView() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const [activeTab, setActiveTab] = useState<TabKey>("total");

  const initialFilters = useMemo(
    () => defaultKpiFilters(user?.clientShortname),
    [user?.clientShortname],
  );

  const streamExtra = useMemo(() => ({ tab: activeTab }), [activeTab]);

  const mergePayload = useCallback(
    (acc: Partial<InboundDashboard>, event: string, payload: unknown) =>
      mergeInboundPayload(acc, event, payload),
    [],
  );

  const invalidateCache = useCallback(async () => {
    if (isAuthenticated) await apiInvalidateKpiCache(null, "inbound");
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
  } = useKpiProgressiveDashboard<InboundDashboard>({
    authenticated: isAuthenticated,
    authReady: !authLoading,
    initialFilters,
    dataset: "inbound",
    streamExtra,
    mergePayload,
    onInvalidateCache: invalidateCache,
  });

  const resetFilters = useCallback(() => {
    handleFilterChange({ year: "All", month: "All", period: "All" });
  }, [handleFilterChange]);

  const fetchDetailPage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetInboundDetail(null, f, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const fetchLateAsnsPage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetInboundTable(null, f, activeTab, "late_asns", page, pageSize, signal);
    },
    [isAuthenticated, activeTab],
  );

  const fetchTopProductsPage = useCallback(
    (f: KpiFilterState, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetInboundTable(null, f, activeTab, "top_products", page, pageSize, signal);
    },
    [isAuthenticated, activeTab],
  );

  const tabData = data?.tab;
  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";

  const emptyHint =
    appliedFilters.client !== "All"
      ? `Try widening month or year for ${appliedFilters.client}.`
      : "Try selecting a different year.";

  return (
    <KpiModuleFrame titleKey="kpi.inbound.title" subtitleKey="kpi.inbound.subtitle">
      <KpiFiltersBar
        filters={filters}
        meta={data?.meta}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={loading || refreshing}
        updatedAt={dataUpdatedAt || zoneTimestamps.summary}
      />

      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label="Recalculating inbound KPIs…" />
      )}

      {loading && !data && (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      )}

      {error && <div className="glass-card mb-4 border-red-400/30 p-4 text-red-300">{error}</div>}

      {data?.error && !data.empty && (
        <div className="glass-card mb-4 border-red-400/30 p-4 text-red-300">{data.error}</div>
      )}

      {data?.empty && (
        <div className="glass-card p-6 text-quick-gray-light">
          {data.message ?? data.error ?? "No inbound analytics data available."}
        </div>
      )}

      {data && !data.empty && (
        <div
          key={`${appliedFilters.year}-${appliedFilters.month}-${appliedFilters.period}-${appliedFilters.client}`}
          className="transition-opacity duration-300 ease-out"
          style={{ opacity: refreshing ? 0.85 : 1 }}
        >
          <KpiSectionTitle
            title="Orders Compliance"
            updatedAt={zoneTimestamps.summary ?? zoneTimestamps.charts}
            onRefresh={() => refreshZone("all")}
            refreshing={zoneRefreshing === "summary" || zoneRefreshing === "charts"}
          />

          <div className="mb-4 flex flex-wrap gap-2">
            {TAB_OPTIONS.map(({ key, label }) => (
              <button
                key={key}
                type="button"
                onClick={() => setActiveTab(key)}
                className={`rounded-lg px-4 py-2 text-sm font-semibold uppercase transition ${
                  activeTab === key
                    ? "bg-quick-yellow text-quick-black"
                    : "border border-white/10 text-quick-gray-light hover:bg-white/5"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tabData && chartsReady && (
            <InboundTabContent
              tab={tabData}
              tabLoading={refreshing}
              emptyHint={emptyHint}
              onResetFilters={resetFilters}
              zoneTimestamps={zoneTimestamps}
              zoneRefreshing={zoneRefreshing}
              onRefreshZone={refreshZone}
            />
          )}

          {data.measurementHelp && (
            <HelpPanel title={data.measurementHelp.title} body={data.measurementHelp.body} />
          )}

          {(data.lateAsnsMeta?.totalRows ?? 0) > 0 && (
            <>
              <SectionTitle>Late ASNs</SectionTitle>
              <LazyLateTable
                title="Late ASNs"
                downloadFilename="late_asns.csv"
                totalRows={data.lateAsnsMeta!.totalRows}
                filters={appliedFilters}
                fetchPage={fetchLateAsnsPage}
              />
            </>
          )}

          {(data.topProductsMeta?.totalRows ?? 0) > 0 && (
            <>
              <SectionTitle>
                Top Received Products
                {appliedFilters.client !== "All" ? ` — ${appliedFilters.client}` : ""}
              </SectionTitle>
              <LazyLateTable
                title="Top Products"
                downloadFilename="top_products.csv"
                totalRows={data.topProductsMeta!.totalRows}
                filters={appliedFilters}
                fetchPage={fetchTopProductsPage}
              />
            </>
          )}

          {data.detailTableMeta && data.detailTableMeta.totalRows > 0 && (
            <>
              <SectionTitle>ASN Detail</SectionTitle>
              <LazyDetailTable
                title="ASN Detail"
                downloadFilename="asn_detail_report.csv"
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

const InboundTabContent = memo(function InboundTabContent({
  tab,
  tabLoading,
  emptyHint,
  onResetFilters,
  zoneTimestamps,
  zoneRefreshing,
  onRefreshZone,
}: {
  tab: InboundTabData;
  tabLoading?: boolean;
  emptyHint: string;
  onResetFilters: () => void;
  zoneTimestamps?: KpiZoneTimestamps;
  zoneRefreshing?: KpiZone | null;
  onRefreshZone?: (zone: KpiZone | "all") => void;
}) {
  const [chartSection, setChartSection] = useState<ChartSection>("monthly");
  const s = tab.summary;
  const deltas = tab.summaryDeltas;

  const expectedOption = useMemo(
    () => expectedReceivedOption(tab.charts.expectedReceived),
    [tab.charts.expectedReceived],
  );

  const onTimeOption = useMemo(
    () => ordersOnTimeOption(tab.charts.ordersOnTime),
    [tab.charts.ordersOnTime],
  );

  return (
    <div
      className={`space-y-6 transition-all duration-300 ease-out ${tabLoading ? "opacity-80" : "opacity-100"}`}
    >
      <KpiGrid cols={3}>
        <KpiCard
          label="Total Orders"
          value={formatNumber(s.total_orders)}
          accent="yellow"
          delta={summaryDelta(deltas, "total_orders")}
          deltaDrivesAccent
          reserveSublabelSpace
        />
        <KpiCard
          label="On Time"
          value={formatPct(s.on_time_pct)}
          sublabel={`${formatNumber(s.on_time_orders)} / ${formatNumber(s.total_orders)}`}
          accent="green"
          delta={summaryDelta(deltas, "on_time_pct")}
          deltaDrivesAccent
        />
        <KpiCard
          label="Late"
          value={formatPct(s.late_pct)}
          sublabel={`${formatNumber(s.late_orders)} / ${formatNumber(s.total_orders)}`}
          accent="red"
          delta={summaryDelta(deltas, "late_pct")}
          deltaDrivesAccent
        />
      </KpiGrid>

      <div>
        <SectionTitle>Orders Quantities</SectionTitle>
        <KpiGrid cols={5}>
          <KpiCard
            label="Quantity Expected"
            value={formatNumber(s.quantity_expected)}
            delta={summaryDelta(deltas, "quantity_expected")}
            deltaDrivesAccent
          />
          <KpiCard
            label="Quantity Received"
            value={formatNumber(s.quantity_received)}
            delta={summaryDelta(deltas, "quantity_received")}
            deltaDrivesAccent
          />
          <KpiCard
            label="Quantity Pending"
            value={formatNumber(s.quantity_pending)}
            delta={summaryDelta(deltas, "quantity_pending")}
            deltaDrivesAccent
          />
          <KpiCard
            label="Lines"
            value={formatNumber(s.total_lines)}
            delta={summaryDelta(deltas, "total_lines")}
            deltaDrivesAccent
          />
          <KpiCard
            label="% Quantity Received"
            value={formatPct(s.quantity_received_pct)}
            delta={summaryDelta(deltas, "quantity_received_pct")}
            deltaDrivesAccent
          />
        </KpiGrid>
      </div>

      <div>
        <KpiSectionTitle
          title="Analytics Charts"
          updatedAt={zoneTimestamps?.charts}
          onRefresh={onRefreshZone ? () => onRefreshZone("charts") : undefined}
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
            title="Orders On Time"
            subtitle="Monthly on-time performance"
            height={360}
            exportFilename="inbound-orders-on-time"
            empty={tab.charts.ordersOnTime.length === 0}
            emptyMessage="No on-time trend data for selected filters."
            emptyHint={emptyHint}
            onResetFilters={onResetFilters}
          >
            <LazyEChart
              option={onTimeOption}
              height={360}
              dataPointCount={tab.charts.ordersOnTime.length}
              skeletonVariant="line"
            />
          </ChartCard>
        )}

        {chartSection === "volumeTrends" && (
          <ChartCard
            title="Expected vs Received"
            subtitle="Monthly quantity expected and received"
            height={360}
            exportFilename="inbound-expected-vs-received"
            empty={tab.charts.expectedReceived.length === 0}
            emptyMessage="No historical quantity data for selected filters."
            emptyHint={emptyHint}
            onResetFilters={onResetFilters}
          >
            <LazyEChart
              option={expectedOption}
              height={360}
              dataPointCount={tab.charts.expectedReceived.length}
              skeletonVariant="combo"
            />
          </ChartCard>
        )}
      </div>
    </div>
  );
});
