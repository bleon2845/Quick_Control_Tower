"use client";

import { useMemo, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useBrokerageProgressiveDashboard } from "@/features/transport/hooks/useBrokerageProgressiveDashboard";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { isGrowthColumn } from "@/lib/financeTableFormat";
import { PageHeader } from "@/shared/ui/page-header";
import { Button } from "@/shared/ui/button";
import { RefreshIndicator } from "@/shared/ui/refresh-indicator";
import { SectionTitle } from "@/shared/ui/section-title";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";
import BrokerageFiltersPanel from "@/features/transport/components/BrokerageFiltersPanel";
import TransportFreightQuotes from "@/features/transport/components/TransportFreightQuotes";
import TransportServicesReport from "@/features/transport/components/TransportServicesReport";
import TransportSummaryPanel from "@/features/transport/components/TransportSummaryPanel";
import TransportStaticTable from "@/features/transport/components/TransportStaticTable";
import { TransportChartPanel } from "@/features/transport/components/TransportChart";
import {
  clientCumulativeOption,
  newClientsOption,
  repTrendOption,
} from "@/features/transport/charts/options";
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


function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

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

function growthFields(source: object): Record<string, unknown> {
  const fields: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(source)) {
    if (isGrowthColumn(key)) fields[key] = value;
  }
  return fields;
}

function keepGrowthColumns(
  display: Record<string, unknown>,
  source: object,
): Record<string, unknown> {
  return { ...display, ...growthFields(source) };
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
    return keepGrowthColumns(base, r);
  });
}

function MetricCard({ title, value, subtitle, accentColor }: { title: string; value: string; subtitle?: string; accentColor?: string }) {
  const edge =
    accentColor === "#4ADE80" ? "border-l-series-pos" : accentColor === "#FF5C5C" ? "border-l-error-ink" : accentColor === "#FDD402" ? "border-l-cabina-y" : "border-l-cabina-t3";
  return (
    <article className={`rounded-xl border border-cabina-b1 border-l-4 bg-cabina-s1 p-4 shadow-card ${edge}`}>
      <p className="truncate text-[12.5px] font-medium text-cabina-t2">{title}</p>
      <p className="mt-2 text-[22px] font-semibold leading-none text-cabina-t1 tabular-nums">{value}</p>
      {subtitle ? <p className="mt-2 text-[12px] text-cabina-t2">{subtitle}</p> : null}
    </article>
  );
}

function MetricRow({ children }: { children: ReactNode }) {
  return (
    <div className="mb-3 overflow-x-auto">
      <div className="grid w-max min-w-full gap-2" style={{ gridAutoFlow: "column", gridAutoColumns: "minmax(12rem, 1fr)" }}>
        {children}
      </div>
    </div>
  );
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
    phase,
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
      ...growthFields(row),
    }));
  }, [data?.tables?.clients.ranking]);

  const clientByLineaRows = useMemo(() => {
    return (data?.tables?.clients.detail?.byLinea ?? []).map((row) => ({
      Line: (row.linea || "—").toUpperCase(),
      "#": count(row.count),
      USD: money(row.usd),
      "Margin %": ratioPct(row.margenPct),
      ...growthFields(row),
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
      ...growthFields(row),
    }));
  }, [data?.tables?.ranking.reps]);

  const newClientRows = useMemo(() => {
    return (data?.tables?.ranking.newClients ?? []).map((row) => ({
      Client: row.client,
      Line: (row.linea || "—").toUpperCase(),
      "Sales Rep": row.comercial || "—",
      "First service": row.firstDate || "—",
      USD: money2(row.usd),
      ...growthFields(row),
    }));
  }, [data?.tables?.ranking.newClients]);

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  if (loading && !data) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
        <BlockSkeleton />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
        <ErrorState title={t("brokerage.retry")} detail={error} retryLabel={t("brokerage.retry")} onRetry={() => refresh()} />
      </div>
    );
  }

  if (!filters) {
    return null;
  }

  const tables = data?.tables;
  const contentOpacity = refreshing ? "opacity-[0.85] transition-opacity" : "opacity-100 transition-opacity";

  return (
    <div data-theme="cabina" className="-m-3 min-h-full space-y-4 bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("brokerage.title")}
        subtitle={t("brokerage.subtitle")}
        actions={
          <Button variant="secondary" busy={refreshing} onClick={() => refresh()}>
            {t("brokerage.refresh")}
          </Button>
        }
      />
      {refreshing ? (
        <RefreshIndicator
          phase={phase === "tables" ? "tables_meta" : phase === "idle" ? "summary" : phase}
          label={t("brokerage.recalculating")}
        />
      ) : null}
      <BrokerageFiltersPanel
        meta={meta}
        filters={filters}
        onChange={handleFilterChange}
        transitStatuses={tables?.transit.statusFilters ?? []}
      />

      <div
        className="flex gap-1 overflow-x-auto border-b border-cabina-b1"
        role="tablist"
        aria-label={t("brokerage.title")}
        onKeyDown={(event) => {
          if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
          event.preventDefault();
          const index = TABS.findIndex((item) => item.id === tab);
          const next = event.key === "ArrowRight" ? (index + 1) % TABS.length : (index - 1 + TABS.length) % TABS.length;
          setTab(TABS[next].id);
        }}
      >
        {TABS.map((item) => {
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              tabIndex={active ? 0 : -1}
              onClick={() => setTab(item.id)}
              className={`h-[38px] whitespace-nowrap border-b-2 px-4 text-[13px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y ${
                active ? "border-cabina-y text-cabina-t1" : "border-transparent text-cabina-t2"
              }`}
            >
              {t(item.labelKey)}
            </button>
          );
        })}
      </div>

      <div className={contentOpacity}>
        {tab === "quotes" ? <TransportFreightQuotes embedded /> : null}
        {tab === "resumen" ? (
          <div className="space-y-2">
            <TransportSummaryPanel filters={filters} />
            <TransportServicesReport filters={filters} />
          </div>
        ) : null}

        {tab === "booking" && tables ? (
          <div className="space-y-2">
            <SectionTitle title={t("brokerage.tabs.booking")} />
            <MetricRow>
              <MetricCard
                title={t("brokerage.booking.count")}
                value={count(tables.booking.count)}
                accentColor={ACCENT.red}
              />
              <MetricCard
                title={t("brokerage.booking.usdRisk")}
                value={money(tables.booking.usdRisk)}
                accentColor={ACCENT.red}
              />
              <MetricCard
                title={t("brokerage.booking.utilidad")}
                value={money(tables.booking.utilidadPotencial)}
                accentColor={ACCENT.amber}
              />
            </MetricRow>
            {bookingTableRows.length > 0 ? (
              <TransportStaticTable
                title={t("brokerage.tables.booking")}
                rows={bookingTableRows}
                growthStatus={tables?.booking.growthStatus}
                downloadFilename="transport-pending-booking.csv"
                emptyLabel={t("brokerage.booking.empty")}
              />
            ) : (
              <p className="px-4 py-8 text-center text-sm text-cabina-t2">
                {t("brokerage.booking.empty")}
              </p>
            )}
          </div>
        ) : null}

        {tab === "transito" && tables ? (
          <div className="space-y-2">
            <SectionTitle title={t("brokerage.tabs.transito")} />
            {transitTableRows.length > 0 ? (
              <TransportStaticTable
                title={t("brokerage.tables.transit")}
                rows={transitTableRows}
                growthStatus={tables?.transit.growthStatus}
                downloadFilename="transport-in-transit.csv"
                emptyLabel={t("brokerage.transit.empty")}
              />
            ) : (
              <p className="px-4 py-8 text-center text-sm text-cabina-t2">
                {t("brokerage.transit.empty")}
              </p>
            )}
          </div>
        ) : null}

        {tab === "clientes" && tables ? (
          <div className="space-y-2">
            {(filters.client ?? "ALL") === "ALL" ? (
              <>
                <SectionTitle title={t("brokerage.tabs.clientes")} />
                <MetricRow>
                  <MetricCard
                    title={t("brokerage.clients.count")}
                    value={count(tables.clients.count)}
                    accentColor={ACCENT.yellow}
                  />
                  <MetricCard
                    title={t("brokerage.clients.top5")}
                    value={ratioPct(tables.clients.top5Pct)}
                    accentColor={ACCENT.amber}
                  />
                  <MetricCard
                    title={t("brokerage.clients.top10")}
                    value={ratioPct(tables.clients.top10Pct)}
                    accentColor={ACCENT.amber}
                  />
                </MetricRow>
                <TransportStaticTable
                  title={t("brokerage.tables.clients")}
                  rows={clientRankingRows}
                  growthStatus={tables?.clients.growthStatus}
                  downloadFilename="transport-clients-ranking.csv"
                />
              </>
            ) : tables.clients.detail ? (
              <>
                <SectionTitle title={tables.clients.detail.client} />
                <MetricRow>
                  <MetricCard
                    title={t("brokerage.clients.detailUsd")}
                    value={money(tables.clients.detail.usd)}
                    subtitle={`${count(tables.clients.detail.count)} servicios`}
                    accentColor={ACCENT.yellow}
                  />
                  <MetricCard
                    title={t("brokerage.clients.detailMargin")}
                    value={ratioPct(tables.clients.detail.margenPct)}
                    accentColor={ACCENT.green}
                  />
                  <MetricCard
                    title={t("brokerage.clients.detailRep")}
                    value={tables.clients.detail.comercialPrincipal}
                    accentColor={ACCENT.white}
                  />
                  <MetricCard
                    title={t("brokerage.clients.detailAge")}
                    value={tables.clients.detail.antiguedad || "—"}
                    accentColor={ACCENT.amber}
                  />
                </MetricRow>
                <div className="grid gap-4 lg:grid-cols-2">
                  <TransportChartPanel
                    title={t("brokerage.clients.cumulative")}
                    option={clientCum}
                    height={360}
                    exportFilename="transport-client-cumulative"
                    emptyMessage={t("brokerage.charts.emptyCumulative")}
                    label={t("brokerage.clients.cumulative")}
                  />
                  <TransportStaticTable
                    title={t("brokerage.tables.clientByLine")}
                    rows={clientByLineaRows}
                    growthStatus={tables?.clients.detail?.growthStatus}
                    downloadFilename="transport-client-by-linea.csv"
                  />
                </div>
              </>
            ) : null}
          </div>
        ) : null}

        {tab === "comercial" && tables ? (
          <div className="space-y-2">
            <SectionTitle title={t("brokerage.tabs.comercial")} />
            <p className="mb-2 text-xs text-amber-300">{t("brokerage.ranking.note")}</p>
            <TransportStaticTable
              title={t("brokerage.tables.ranking")}
              rows={rankingRepRows}
              growthStatus={tables?.ranking.growthStatus}
              downloadFilename="transport-sales-ranking.csv"
            />
            <TransportChartPanel
              title={t("brokerage.ranking.trendTitle")}
              option={repTrend}
              height={360}
              exportFilename="transport-rep-trend"
              emptyMessage={t("brokerage.charts.emptyTrend")}
              label={t("brokerage.ranking.trendTitle")}
            />
            <TransportChartPanel
              title={t("brokerage.ranking.newClientsTitle")}
              option={newClientsChart}
              height={360}
              exportFilename="transport-new-clients"
              emptyMessage={t("brokerage.charts.emptyNewClients")}
              label={t("brokerage.ranking.newClientsTitle")}
            />
            {newClientRows.length > 0 ? (
              <TransportStaticTable
                title={`${t("brokerage.ranking.newClientsList")} (${tables.ranking.lastMonthWithData || "—"})`}
                rows={newClientRows}
                growthStatus={tables.ranking.newClientsGrowthStatus}
                downloadFilename="transport-new-clients.csv"
              />
            ) : (
              <p className="px-4 py-6 text-center text-sm text-cabina-t2">
                {t("brokerage.ranking.noNewClients")}
              </p>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
