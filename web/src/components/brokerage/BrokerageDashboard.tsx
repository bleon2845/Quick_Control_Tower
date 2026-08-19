"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useBrokerageProgressiveDashboard } from "@/hooks/useBrokerageProgressiveDashboard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import FinanceMetricCard, { FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import { SectionTitle } from "@/components/kpi/KpiCard";
import BrokerageFiltersPanel from "@/components/brokerage/BrokerageFiltersPanel";
import TransportStaticTable from "@/components/brokerage/TransportStaticTable";
import {
  clientCumulativeOption,
  monthlyServicesOption,
  newClientsOption,
  repTrendOption,
} from "@/components/brokerage/charts/options";
import type { BrokerageShipmentRow, BrokerageTab } from "@/types/brokerage";

/** page-ui.md accent tokens */
const ACCENT = {
  yellow: "#FDD402",
  silver: "#A5A5A5",
  green: "#A9FD02",
  red: "#EF4444",
  amber: "#FBBF24",
  white: "#FFFFFF",
} as const;

function fmtUsd(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

function fmtUsd2(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n);
}

function fmtPct(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return `${(n * 100).toFixed(1)}%`;
}

function fmtNum(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("en-US").format(n);
}

function shipmentRowsToTable(
  rows: BrokerageShipmentRow[],
  variant: "booking" | "transit",
): Record<string, unknown>[] {
  return rows.map((r) => {
    const costDisplay = r.noCost
      ? "Sin costo"
      : `${fmtUsd2(r.cost)} (${r.costSource === "Estimado" ? "Est." : "Real"})`;
    const base: Record<string, unknown> = {
      "BOL#": r.bolNumber || r.bolId || "—",
    };
    if (variant === "booking") {
      base["Fecha"] = r.date || "—";
    }
    base["Est. PU"] = r.estPuDate || "—";
    if (variant === "booking") {
      base["Días"] = `${fmtNum(r.daysPending)} d`;
    } else {
      base["Due"] = r.dueDate || "—";
    }
    Object.assign(base, {
      Línea: (r.linea || "—").toUpperCase(),
      Comercial: r.comercial || "—",
      "Third Party": r.thirdParty || "—",
      Lane: r.lane || "—",
      Estado: r.estado || "—",
      Tarifa: fmtUsd2(r.billTo),
      Costo: costDisplay,
      Utilidad: r.noCost ? "—" : fmtUsd2(r.marginUsd),
      "Profit %": r.noCost ? "—" : fmtPct(r.marginPct),
    });
    if (variant === "transit") {
      base["Carrier"] = r.carrier || "—";
    }
    return base;
  });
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

  const monthlyOption = useMemo(
    () => (data?.charts?.monthlyServices ? monthlyServicesOption(data.charts.monthlyServices) : null),
    [data?.charts?.monthlyServices],
  );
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

  const monthlyTableRows = useMemo(() => {
    const table = data?.charts?.monthlyServices.table ?? [];
    return table.map((row) => ({
      Mes: row.label,
      "# LTL": fmtNum(row.ltlCount),
      "USD LTL": fmtUsd(row.ltlUsd),
      "# FTL": fmtNum(row.ftlCount),
      "USD FTL": fmtUsd(row.ftlUsd),
      "# Total": fmtNum(row.totalCount),
      "USD Total": fmtUsd(row.totalUsd),
    }));
  }, [data?.charts?.monthlyServices.table]);

  const funnelRows = useMemo(() => {
    return (data?.summary?.funnel ?? []).map((f) => ({
      Etapa: f.etapa,
      "#": fmtNum(f.count),
      USD: fmtUsd(f.usd),
      "%": fmtPct(f.pct),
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
      Cliente: row.client,
      Línea: (row.linea || "—").toUpperCase(),
      Comercial: row.comercial,
      "# Servicios": fmtNum(row.count),
      USD: fmtUsd(row.usd),
      "%": fmtPct(row.pct),
      "% Acum.": fmtPct(row.cumPct),
    }));
  }, [data?.tables?.clients.ranking]);

  const clientByLineaRows = useMemo(() => {
    return (data?.tables?.clients.detail?.byLinea ?? []).map((row) => ({
      Línea: (row.linea || "—").toUpperCase(),
      "#": fmtNum(row.count),
      USD: fmtUsd(row.usd),
      "Margen %": fmtPct(row.margenPct),
    }));
  }, [data?.tables?.clients.detail?.byLinea]);

  const rankingRepRows = useMemo(() => {
    return (data?.tables?.ranking.reps ?? []).map((row) => ({
      Comercial: row.comercial,
      Línea: (row.linea || "—").toUpperCase(),
      "#": fmtNum(row.count),
      USD: fmtUsd(row.usd),
      "Margen $": fmtUsd(row.margenUsd),
      "Margen %": fmtPct(row.margenPct),
      Ticket: fmtUsd(row.ticketProm),
    }));
  }, [data?.tables?.ranking.reps]);

  const newClientRows = useMemo(() => {
    return (data?.tables?.ranking.newClients ?? []).map((row) => ({
      Cliente: row.client,
      Línea: (row.linea || "—").toUpperCase(),
      Comercial: row.comercial || "—",
      "Primer servicio": row.firstDate || "—",
      USD: fmtUsd2(row.usd),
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
            <div className="mt-6 rounded-xl border border-quick-yellow/20 bg-gradient-to-r from-quick-gray-dark to-quick-black px-5 py-4 text-sm text-white">
              {summary.insight}
            </div>

            <SectionTitle>{t("brokerage.resumen.performance")}</SectionTitle>
            <FinanceMetricCardRow>
              <FinanceMetricCard
                title={t("brokerage.resumen.facturado")}
                value={fmtUsd(summary.facturado)}
                accentColor={ACCENT.yellow}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.promedio")}
                value={fmtUsd(summary.promedioMensual)}
                accentColor={ACCENT.silver}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.margen")}
                value={fmtPct(summary.margenPct)}
                accentColor={ACCENT.green}
              />
            </FinanceMetricCardRow>

            <ChartCard title={t("brokerage.resumen.monthlyTitle")} subtitle={t("brokerage.resumen.monthlyNote")}>
              {monthlyOption ? <LazyEChart option={monthlyOption} height={300} /> : null}
            </ChartCard>

            <TransportStaticTable
              title={t("brokerage.tables.monthly")}
              rows={monthlyTableRows}
              downloadFilename="transport-monthly-services.csv"
            />

            <SectionTitle>{t("brokerage.resumen.funnel")}</SectionTitle>
            <p className="mb-2 text-xs text-amber-300">{t("brokerage.resumen.funnelNote")}</p>
            <TransportStaticTable
              title={t("brokerage.tables.funnel")}
              rows={funnelRows}
              downloadFilename="transport-funnel.csv"
            />

            <SectionTitle>{t("brokerage.resumen.alerts")}</SectionTitle>
            <div className="mb-6 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <FinanceMetricCard
                title={t("brokerage.resumen.pendBooking")}
                value={fmtNum(summary.pendientesBooking)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.oldest")}
                value={fmtNum(summary.masAntiguoDias)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.inTransit")}
                value={fmtNum(summary.enTransito)}
                accentColor={ACCENT.yellow}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.canceled")}
                value={fmtNum(summary.cancelados)}
                accentColor={ACCENT.amber}
              />
            </div>

            <SectionTitle>{t("brokerage.resumen.clientConcentration")}</SectionTitle>
            <div className="mb-6 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <FinanceMetricCard
                title={t("brokerage.resumen.clients")}
                value={fmtNum(summary.clientesActivos)}
                accentColor={ACCENT.white}
              />
              <FinanceMetricCard
                title={t("brokerage.resumen.top5")}
                value={fmtPct(summary.top5Pct)}
                accentColor={ACCENT.amber}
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
                value={fmtNum(tables.booking.count)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.booking.usdRisk")}
                value={fmtUsd(tables.booking.usdRisk)}
                accentColor={ACCENT.red}
              />
              <FinanceMetricCard
                title={t("brokerage.booking.utilidad")}
                value={fmtUsd(tables.booking.utilidadPotencial)}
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
                    value={fmtNum(tables.clients.count)}
                    accentColor={ACCENT.yellow}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.top5")}
                    value={fmtPct(tables.clients.top5Pct)}
                    accentColor={ACCENT.amber}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.top10")}
                    value={fmtPct(tables.clients.top10Pct)}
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
                    value={fmtUsd(tables.clients.detail.usd)}
                    subtitle={`${fmtNum(tables.clients.detail.count)} servicios`}
                    accentColor={ACCENT.yellow}
                  />
                  <FinanceMetricCard
                    title={t("brokerage.clients.detailMargin")}
                    value={fmtPct(tables.clients.detail.margenPct)}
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
                  <ChartCard title={t("brokerage.clients.cumulative")}>
                    {clientCum ? <LazyEChart option={clientCum} height={260} /> : null}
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
            <ChartCard title={t("brokerage.ranking.trendTitle")}>
              {repTrend ? <LazyEChart option={repTrend} height={320} /> : null}
            </ChartCard>
            <ChartCard title={t("brokerage.ranking.newClientsTitle")}>
              {newClientsChart ? <LazyEChart option={newClientsChart} height={240} /> : null}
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
