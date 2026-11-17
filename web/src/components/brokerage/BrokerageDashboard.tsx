"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useBrokerageProgressiveDashboard } from "@/hooks/useBrokerageProgressiveDashboard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import FinanceMetricCard, {
  formatUsd,
  FinanceMetricCardRow,
} from "@/components/finance/FinanceMetricCard";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { SectionTitle } from "@/components/kpi/KpiCard";
import BrokerageFiltersPanel from "@/components/brokerage/BrokerageFiltersPanel";
import TransportQuotesTab from "@/components/brokerage/TransportQuotesTab";
import TransportServicesReport from "@/components/brokerage/TransportServicesReport";
import TransportSummaryPanel from "@/components/brokerage/TransportSummaryPanel";
import TransportStaticTable from "@/components/brokerage/TransportStaticTable";
import {
  clientCumulativeOption,
  newClientsOption,
  repTrendOption,
} from "@/components/brokerage/charts/options";
import { type BrokerageShipmentRow, type BrokerageTab } from "@/types/brokerage";

/** Status accents understood by accentToStatus. */
const ACCENT = {
  yellow: "#FDD402",
  silver: "#A5A5A5",
  green: "#4ADE80",
  red: "#FF5C5C",
  amber: "#FDD402",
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

const TABS: Array<{ id: BrokerageTab; labelKey: string }> = [
  { id: "resumen", labelKey: "brokerage.tabs.resumen" },
  { id: "quotes", labelKey: "brokerage.tabs.quotes" },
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
                  ? "border-quick-yellow text-ledger-ink"
                  : "border-transparent text-ledger-ink-2 hover:border-quick-yellow/50 hover:text-ledger-ink"
              }`}
            >
              {t(item.labelKey)}
            </button>
          );
        })}
      </div>

      <div className={contentOpacity}>
        {tab === "quotes" ? <TransportQuotesTab filters={filters} /> : null}
        {tab === "resumen" ? (
          <div className="space-y-2">
            <TransportSummaryPanel filters={filters} />
            <TransportServicesReport filters={filters} />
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
