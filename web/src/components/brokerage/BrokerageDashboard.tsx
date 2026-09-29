"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useBrokerageProgressiveDashboard } from "@/hooks/useBrokerageProgressiveDashboard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { QCT_COLORS } from "@/components/kpi/charts/theme";
import FinanceMetricCard, {
  formatUsd,
  FinanceMetricCardRow,
} from "@/components/finance/FinanceMetricCard";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { SectionTitle } from "@/components/kpi/KpiCard";
import BrokerageFiltersPanel from "@/components/brokerage/BrokerageFiltersPanel";
import TransportStaticTable from "@/components/brokerage/TransportStaticTable";
import {
  clientCumulativeOption,
  monthlyServicesOption,
  newClientsOption,
  repTrendOption,
  usStateMapOption,
  type UsMapMetric,
} from "@/components/brokerage/charts/options";
import { ensureUsaMapRegistered } from "@/components/brokerage/charts/registerUsaMap";
import type { BrokerageMode, BrokerageShipmentRow, BrokerageTab } from "@/types/brokerage";

/** cards-ui.md §9.3 Outbound accents (emerald-400 / red-400) + Transport tokens */
const ACCENT = {
  yellow: QCT_COLORS.yellow,
  silver: "#A5A5A5",
  green: "#34D399",
  red: "#F87171",
  amber: "#FBBF24",
  white: "#FFFFFF",
} as const;


function money(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return formatUsd(n);
}

function money2(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n);
}

/** API sends ratios 0–1; formatPct expects percentage points. */
function ratioPct(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return formatPct(n * 100);
}

/** Signed % for MoM growth columns (Commercial YTD tone parsing). */
function signedRatioPct(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  const pct = n * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${formatPct(pct)}`;
}

function count(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return formatNumber(n);
}

function shipmentRowsToTable(
  rows: BrokerageShipmentRow[],
  variant: "booking" | "transit",
): Record<string, unknown>[] {
  return rows.map((r) => {
    const costDisplay = r.noCost
      ? "No cost"
      : `${money2(r.cost)} (${r.costSource === "Estimado" ? "Est." : "Real"})`;
    const base: Record<string, unknown> = {
      "BOL#": r.bolNumber || r.bolId || "—",
    };
    if (variant === "booking") {
      base["Date"] = r.date || "—";
    }
    base["Est. PU"] = r.estPuDate || "—";
    if (variant === "booking") {
      base["Days"] = `${count(r.daysPending)} d`;
    } else {
      base["Due"] = r.dueDate || "—";
    }
    Object.assign(base, {
      Line: (r.linea || "—").toUpperCase(),
      "Sales Rep": r.comercial || "—",
      "Third Party": r.thirdParty || "—",
      Lane: r.lane || "—",
      Status: r.estado || "—",
      Rate: money2(r.billTo),
      Cost: costDisplay,
      Profit: r.noCost ? "—" : money2(r.marginUsd),
      "Profit %": r.noCost ? "—" : ratioPct(r.marginPct),
    });
    if (variant === "transit") {
      base["Carrier"] = r.carrier || "—";
    }
    return base;
  });
}

/** Accent per funnel stage (cards-ui Transport palette). */
function funnelStageAccent(etapa: string): string {
  const key = etapa.toLowerCase();
  if (
    key.includes("pending") ||
    key.includes("pendiente") ||
    key.includes("canceled") ||
    key.includes("cancelado")
  ) {
    return ACCENT.red;
  }
  if (key.includes("transit") || key.includes("transito")) return ACCENT.yellow;
  if (key.includes("delivered") || key.includes("entregado")) return ACCENT.silver;
  if (key.includes("invoiced") || key.includes("facturado")) return ACCENT.green;
  return ACCENT.yellow;
}

function funnelStageTitle(etapa: string): string {
  return etapa.replace(/^\d+\.\s*/, "");
}

const TABS: Array<{ id: BrokerageTab; labelKey: string }> = [
  { id: "resumen", labelKey: "brokerage.tabs.resumen" },
  { id: "booking", labelKey: "brokerage.tabs.booking" },
  { id: "transito", labelKey: "brokerage.tabs.transito" },
  { id: "clientes", labelKey: "brokerage.tabs.clientes" },
  { id: "comercial", labelKey: "brokerage.tabs.comercial" },
];

export default function BrokerageDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [tab, setTab] = useState<BrokerageTab>("resumen");
  const [monthlyChartMode, setMonthlyChartMode] = useState<BrokerageMode>("ALL");
  const [usMapMetric, setUsMapMetric] = useState<UsMapMetric>("count");
  const [usaMapReady, setUsaMapReady] = useState(false);

  const {
    meta,
    filters,
    data,
    loading,
    refreshing,
    error,
    handleFilterChange,
    refresh,
  } = useBrokerageProgressiveDashboard(isAuthenticated, !authLoading);

  useEffect(() => {
    let cancelled = false;
    void ensureUsaMapRegistered().then((ok) => {
      if (!cancelled) setUsaMapReady(ok);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const monthlyOption = useMemo(
    () =>
      data?.charts?.monthlyServices
        ? monthlyServicesOption(data.charts.monthlyServices, monthlyChartMode)
        : null,
    [data?.charts?.monthlyServices, monthlyChartMode],
  );

  const usMapOption = useMemo(() => {
    if (!usaMapReady || !data?.charts?.usStateMap?.states?.length) return null;
    return usStateMapOption(data.charts.usStateMap, usMapMetric);
  }, [usaMapReady, data?.charts?.usStateMap, usMapMetric]);

  const topLaneRows = useMemo(() => {
    const rows = [...(data?.charts?.topLanes?.rows ?? [])];
    rows.sort((a, b) => {
      if (usMapMetric === "revenue") return b.revenue - a.revenue;
      if (usMapMetric === "profit") return b.profit - a.profit;
      return b.count - a.count;
    });
    return rows.map((r, idx) => ({
      "#": idx + 1,
      Lane: r.lane,
      "QTY Services": count(r.count),
      "Total Weight": count(r.totalWeight),
      "Total Pieces": count(r.totalPieces),
      Revenue: money(r.revenue),
      Profit: money(r.profit),
      "% Profit": ratioPct(r.profitPct),
      "Profit Order": money2(r.profitOrder),
      "Profit Weight": money2(r.profitWeight),
      "Profit Pieces": money2(r.profitPieces),
    }));
  }, [data?.charts?.topLanes?.rows, usMapMetric]);

  const repTrend = useMemo(
    () => (data?.charts?.repTrend ? repTrendOption(data.charts.repTrend) : null),
    [data?.charts?.repTrend],
  );
  const newClientsChart = useMemo(
    () =>
      data?.charts?.newClientsByMonth ? newClientsOption(data.charts.newClientsByMonth) : null,
    [data?.charts?.newClientsByMonth],
  );
  const clientCum = useMemo(() => {
    const pts = data?.tables?.clients.detail?.cumulative;
    return pts?.length ? clientCumulativeOption(pts) : null;
  }, [data?.tables?.clients.detail?.cumulative]);

  const quoteTableRows = useMemo(() => {
    return (data?.tables?.quotes?.rows ?? []).map((row) => ({
      Date: row.quoteDate || "—",
      "Quote #": row.quoteNumber || "—",
      "Cost Quote ID": row.costQuoteId ?? "—",
      Origin: row.originZip || "—",
      Destination: row.destinationZip || "—",
      Pieces: row.pieces || "—",
      Weight: row.weight == null ? "—" : count(row.weight),
      UOM: row.uom || "—",
      Vendor: row.vendor || "—",
      SCAC: row.scac || "—",
      "Quote Total": row.quoteTotal == null ? "—" : money(row.quoteTotal),
      Line: row.line || "—",
      "Sales Rep": row.salesRep || "—",
      Booked: row.booked ? "Yes" : "No",
      "BOL #": row.bolNumbers || "—",
    }));
  }, [data?.tables?.quotes?.rows]);

  const monthlyTableRows = useMemo(() => {
    const table = data?.charts?.monthlyServices.table ?? [];
    return table.map((row) => ({
      MONTH: row.label,
      "LTL SERVICES": count(row.ltlCount),
      "LTL REVENUE": money(row.ltlUsd),
      "LTL PROFIT": money(row.ltlProfit ?? 0),
      "% PROFIT LTL": ratioPct(row.ltlProfitPct ?? null),
      "GROWTH REVENUE LTL": signedRatioPct(row.ltlRevenueGrowth),
      "GROWTH PROFIT LTL": signedRatioPct(row.ltlProfitGrowth),
      "AVG PROFIT X SERVICE LTL": money2(row.ltlAvgProfitService ?? 0),
      "GROWTH AVG PROFIT X SERVICE LTL": signedRatioPct(row.ltlAvgProfitServiceGrowth),
      "FTL SERVICES": count(row.ftlCount),
      "FTL REVENUE": money(row.ftlUsd),
      "FTL PROFIT": money(row.ftlProfit ?? 0),
      "% PROFIT FTL": ratioPct(row.ftlProfitPct ?? null),
      "GROWTH REVENUE FTL": signedRatioPct(row.ftlRevenueGrowth),
      "GROWTH PROFIT FTL": signedRatioPct(row.ftlProfitGrowth),
      "AVG PROFIT X SERVICE FTL": money2(row.ftlAvgProfitService ?? 0),
      "GROWTH AVG PROFIT X SERVICE FTL": signedRatioPct(row.ftlAvgProfitServiceGrowth),
      "TOTAL SERVICES": count(row.totalCount),
      "TOTAL REVENUE": money(row.revenue ?? row.totalUsd),
      "TOTAL PROFIT": money(row.profit ?? 0),
      "% TOTAL PROFIT": ratioPct(row.profitPct ?? null),
      "TOTAL REVENUE GROWTH": signedRatioPct(row.revenueGrowth),
      "TOTAL PROFIT GROWTH": signedRatioPct(row.profitGrowth),
    }));
  }, [data?.charts?.monthlyServices.table]);

  const funnelRows = useMemo(() => {
    return (data?.summary?.funnel ?? []).map((f) => ({
      Stage: f.etapa,
      "#": count(f.count),
      USD: money(f.usd),
      "% Services": ratioPct(f.pct),
      "% Amount": ratioPct(f.pctAmount ?? null),
      "New since sync": count(f.newSinceSync ?? 0),
    }));
  }, [data?.summary?.funnel]);

  const bookingTableRows = useMemo(
    () => shipmentRowsToTable(data?.tables?.booking.rows ?? [], "booking"),
    [data?.tables?.booking.rows],
  );

  const transitTableRows = useMemo(
    () => shipmentRowsToTable(data?.tables?.transit.rows ?? [], "transit"),
    [data?.tables?.transit.rows],
  );

  const clientRankingRows = useMemo(() => {
    return (data?.tables?.clients.ranking ?? []).map((row, idx) => ({
      "#": idx + 1,
      Client: row.client,
      Line: (row.linea || "—").toUpperCase(),
      "Sales Rep": row.comercial,
      "# Services": count(row.count),
      USD: money(row.usd),
      "%": ratioPct(row.pct),
      "% Cum.": ratioPct(row.cumPct),
    }));
  }, [data?.tables?.clients.ranking]);

  const clientByLineaRows = useMemo(() => {
    return (data?.tables?.clients.detail?.byLinea ?? []).map((row) => ({
      Line: (row.linea || "—").toUpperCase(),
      "#": count(row.count),
      USD: money(row.usd),
      "Margin %": ratioPct(row.margenPct),
    }));
  }, [data?.tables?.clients.detail?.byLinea]);

  const rankingRepRows = useMemo(() => {
    return (data?.tables?.ranking.reps ?? []).map((row) => ({
      "Sales Rep": row.comercial,
      Line: (row.linea || "—").toUpperCase(),
      "#": count(row.count),
      USD: money(row.usd),
      "Margin $": money(row.margenUsd),
      "Margin %": ratioPct(row.margenPct),
      Ticket: money(row.ticketProm),
    }));
  }, [data?.tables?.ranking.reps]);

  const newClientRows = useMemo(() => {
    return (data?.tables?.ranking.newClients ?? []).map((row) => ({
      Client: row.client,
      Line: (row.linea || "—").toUpperCase(),
      "Sales Rep": row.comercial || "—",
      "First service": row.firstDate || "—",
      USD: money2(row.usd),
    }));
  }, [data?.tables?.ranking.newClients]);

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
      <div className="glass-card border-red-400/30 p-4 text-center">
        <p className="text-red-300">{error}</p>
        <button type="button" onClick={() => refresh()} className="btn-primary mt-4 text-sm">
          {t("brokerage.retry")}
        </button>
      </div>
    );
  }

  if (!filters) {
    return null;
  }

  const summary = data?.summary;
  const tables = data?.tables;
  const contentOpacity = refreshing ? "opacity-[0.85] transition-opacity" : "opacity-100 transition-opacity";

  return (
    <div className="space-y-6">
      <BrokerageFiltersPanel
        meta={meta}
        filters={filters}
        onChange={handleFilterChange}
        transitStatuses={tables?.transit.statusFilters ?? []}
      />

      <div className="flex gap-1 overflow-x-auto border-b border-white/10 pb-px">
        {TABS.map((item) => {
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`whitespace-nowrap border-b-2 px-4 py-3 text-sm font-semibold transition ${
                active
                  ? "border-quick-yellow text-quick-yellow"
                  : "border-transparent text-quick-gray-light hover:text-white"
              }`}
            >
              {t(item.labelKey)}
            </button>
          );
        })}
      </div>

      <div className={contentOpacity}>
        {tab === "resumen" && summary ? (
          <div className="space-y-2">
            <SectionTitle>{t("brokerage.resumen.performance")}</SectionTitle>
            <FinanceMetricCardRow>
              <FinanceMetricCard
                title={t("brokerage.resumen.facturado")}
                value={money(summary.facturado)}
                accentColor={ACCENT.yellow}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.promedio")}
                value={money(summary.promedioMensual)}
                accentColor={ACCENT.silver}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.margen")}
                value={ratioPct(summary.margenPct)}
                accentColor={ACCENT.green}
              />
            </FinanceMetricCardRow>

            <ChartCard
              title={t("brokerage.resumen.monthlyTitle")}
              height={400}
              exportFilename="transport-monthly-services-qty"
              empty={!monthlyOption}
              emptyMessage={t("brokerage.charts.emptyMonthly")}
            >
              <div>
                <div className="mb-3 flex gap-2">
                  {(["ALL", "LTL", "FTL"] as BrokerageMode[]).map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setMonthlyChartMode(m)}
                      className={`rounded-md px-3 py-1 text-xs font-semibold uppercase ${
                        monthlyChartMode === m
                          ? "bg-quick-yellow text-quick-black"
                          : "border border-white/10 text-quick-gray-light"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                {monthlyOption ? (
                  <LazyEChart
                    option={monthlyOption}
                    height={320}
                    skeletonVariant="combo"
                    dataPointCount={data?.charts?.monthlyServices.labels.length}
                  />
                ) : null}
              </div>
            </ChartCard>

            <TransportStaticTable
              title={t("brokerage.tables.monthly")}
              rows={monthlyTableRows}
              downloadFilename="transport-monthly-services.csv"
            />

            <TransportStaticTable
              title={`${t("brokerage.tables.quotes")} (${data?.tables?.quotes?.booked ?? 0}/${data?.tables?.quotes?.quoted ?? 0} booked)`}
              rows={quoteTableRows}
              downloadFilename="transport-quotes-vs-booked.csv"
              emptyLabel="No quotes for the selected month."
            />

            <SectionTitle>{t("brokerage.resumen.clientConcentration")}</SectionTitle>
            <FinanceMetricCardRow>
              <FinanceMetricCard
                title={t("brokerage.resumen.clients")}
                value={count(summary.clientesActivos)}
                accentColor={ACCENT.white}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.top5")}
                value={ratioPct(summary.top5Pct)}
                accentColor={ACCENT.amber}
              />
            </FinanceMetricCardRow>

            <SectionTitle>{t("brokerage.resumen.funnel")}</SectionTitle>
            {summary.funnel.length > 0 ? (
              <FinanceMetricCardRow splitDetails>
                {summary.funnel.map((f) => (
                  <FinanceMetricCard
                    key={f.etapa}
                    title={funnelStageTitle(f.etapa)}
                    value={count(f.count)}
                    accentColor={funnelStageAccent(f.etapa)}
                    splitDetails
                    largeValue
                    lines={[
                      `${t("brokerage.funnel.amount")}: ${money(f.usd)}`,
                      `${ratioPct(f.pct)} ${t("brokerage.funnel.pctServices")}`,
                      `${ratioPct(f.pctAmount ?? null)} ${t("brokerage.funnel.pctAmount")}`,
                      `+${count(f.newSinceSync ?? 0)} ${t("brokerage.funnel.newSinceSync")}`,
                    ]}
                  />
                ))}
              </FinanceMetricCardRow>
            ) : null}
            <TransportStaticTable
              title={t("brokerage.tables.funnel")}
              rows={funnelRows}
              downloadFilename="transport-funnel.csv"
            />

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <ChartCard
                title={t("brokerage.resumen.usMapTitle")}
                height={480}
                exportFilename="transport-us-state-map"
                empty={!usMapOption}
                emptyMessage={t("brokerage.charts.emptyUsMap")}
              >
                <div>
                  <div className="mb-3 flex gap-2">
                    {(
                      [
                        { id: "count", label: t("brokerage.resumen.usMapServices") },
                        { id: "revenue", label: t("brokerage.resumen.usMapRevenue") },
                        { id: "profit", label: t("brokerage.resumen.usMapProfit") },
                      ] as Array<{ id: UsMapMetric; label: string }>
                    ).map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setUsMapMetric(m.id)}
                        className={`rounded-md px-3 py-1 text-xs font-semibold uppercase ${
                          usMapMetric === m.id
                            ? "bg-quick-yellow text-quick-black"
                            : "border border-white/10 text-quick-gray-light"
                        }`}
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>
                  {usMapOption ? (
                    <LazyEChart
                      option={usMapOption}
                      height={400}
                      skeletonVariant="bar"
                      dataPointCount={data?.charts?.usStateMap?.states.length}
                    />
                  ) : null}
                </div>
              </ChartCard>

              <TransportStaticTable
                title={t("brokerage.tables.topLanes")}
                rows={topLaneRows}
                downloadFilename="transport-top-lanes.csv"
                emptyLabel={t("brokerage.charts.emptyTopLanes")}
              />
            </div>
          </div>
        ) : null}

        {tab === "booking" && tables ? (
          <div className="space-y-2">
            <SectionTitle>{t("brokerage.tabs.booking")}</SectionTitle>
            <FinanceMetricCardRow>
              <FinanceMetricCard
                title={t("brokerage.booking.count")}
                value={count(tables.booking.count)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.booking.usdRisk")}
                value={money(tables.booking.usdRisk)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.booking.utilidad")}
                value={money(tables.booking.utilidadPotencial)}
                accentColor={ACCENT.amber}
              />
            </FinanceMetricCardRow>
            {bookingTableRows.length > 0 ? (
              <TransportStaticTable
                title={t("brokerage.tables.booking")}
                rows={bookingTableRows}
                downloadFilename="transport-pending-booking.csv"
                emptyLabel={t("brokerage.booking.empty")}
              />
            ) : (
              <p className="px-4 py-8 text-center text-sm text-quick-gray-light">
                {t("brokerage.booking.empty")}
              </p>
            )}
          </div>
        ) : null}

        {tab === "transito" && tables ? (
          <div className="space-y-2">
            <SectionTitle>{t("brokerage.tabs.transito")}</SectionTitle>
            {transitTableRows.length > 0 ? (
              <TransportStaticTable
                title={t("brokerage.tables.transit")}
                rows={transitTableRows}
                downloadFilename="transport-in-transit.csv"
                emptyLabel={t("brokerage.transit.empty")}
              />
            ) : (
              <p className="px-4 py-8 text-center text-sm text-quick-gray-light">
                {t("brokerage.transit.empty")}
              </p>
            )}
          </div>
        ) : null}

        {tab === "clientes" && tables ? (
          <div className="space-y-2">
            {(filters.client ?? "ALL") === "ALL" ? (
              <>
                <SectionTitle>{t("brokerage.tabs.clientes")}</SectionTitle>
                <FinanceMetricCardRow>
                  <FinanceMetricCard
                    title={t("brokerage.clients.count")}
                    value={count(tables.clients.count)}
                    accentColor={ACCENT.yellow}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.top5")}
                    value={ratioPct(tables.clients.top5Pct)}
                    accentColor={ACCENT.amber}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.top10")}
                    value={ratioPct(tables.clients.top10Pct)}
                    accentColor={ACCENT.amber}
                  />
                </FinanceMetricCardRow>
                <TransportStaticTable
                  title={t("brokerage.tables.clients")}
                  rows={clientRankingRows}
                  downloadFilename="transport-clients-ranking.csv"
                />
              </>
            ) : tables.clients.detail ? (
              <>
                <SectionTitle>{tables.clients.detail.client}</SectionTitle>
                <FinanceMetricCardRow>
                  <FinanceMetricCard
                    title={t("brokerage.clients.detailUsd")}
                    value={money(tables.clients.detail.usd)}
                    subtitle={`${count(tables.clients.detail.count)} servicios`}
                    accentColor={ACCENT.yellow}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.detailMargin")}
                    value={ratioPct(tables.clients.detail.margenPct)}
                    accentColor={ACCENT.green}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.detailRep")}
                    value={tables.clients.detail.comercialPrincipal}
                    accentColor={ACCENT.white}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.detailAge")}
                    value={tables.clients.detail.antiguedad || "—"}
                    accentColor={ACCENT.amber}
                  />
                </FinanceMetricCardRow>
                <div className="grid gap-4 lg:grid-cols-2">
                  <ChartCard
                    title={t("brokerage.clients.cumulative")}
                    height={360}
                    exportFilename="transport-client-cumulative"
                    empty={!clientCum}
                    emptyMessage={t("brokerage.charts.emptyCumulative")}
                  >
                    {clientCum ? (
                      <LazyEChart
                        option={clientCum}
                        height={360}
                        skeletonVariant="line"
                        dataPointCount={data?.tables?.clients.detail?.cumulative.length}
                      />
                    ) : null}
                  </ChartCard>
                  <TransportStaticTable
                    title={t("brokerage.tables.clientByLine")}
                    rows={clientByLineaRows}
                    downloadFilename="transport-client-by-linea.csv"
                  />
                </div>
              </>
            ) : null}
          </div>
        ) : null}

        {tab === "comercial" && tables ? (
          <div className="space-y-2">
            <SectionTitle>{t("brokerage.tabs.comercial")}</SectionTitle>
            <p className="mb-2 text-xs text-amber-300">{t("brokerage.ranking.note")}</p>
            <TransportStaticTable
              title={t("brokerage.tables.ranking")}
              rows={rankingRepRows}
              downloadFilename="transport-sales-ranking.csv"
            />
            <ChartCard
              title={t("brokerage.ranking.trendTitle")}
              height={360}
              exportFilename="transport-rep-trend"
              empty={!repTrend}
              emptyMessage={t("brokerage.charts.emptyTrend")}
            >
              {repTrend ? (
                <LazyEChart
                  option={repTrend}
                  height={360}
                  skeletonVariant="line"
                  dataPointCount={data?.charts?.repTrend.months.length}
                />
              ) : null}
            </ChartCard>
            <ChartCard
              title={t("brokerage.ranking.newClientsTitle")}
              height={360}
              exportFilename="transport-new-clients"
              empty={!newClientsChart}
              emptyMessage={t("brokerage.charts.emptyNewClients")}
            >
              {newClientsChart ? (
                <LazyEChart
                  option={newClientsChart}
                  height={360}
                  skeletonVariant="bar"
                  dataPointCount={data?.charts?.newClientsByMonth.labels.length}
                />
              ) : null}
            </ChartCard>
            {newClientRows.length > 0 ? (
              <TransportStaticTable
                title={`${t("brokerage.ranking.newClientsList")} (${tables.ranking.lastMonthWithData || "—"})`}
                rows={newClientRows}
                downloadFilename="transport-new-clients.csv"
              />
            ) : (
              <p className="px-4 py-6 text-center text-sm text-quick-gray-light">
                {t("brokerage.ranking.noNewClients")}
              </p>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
