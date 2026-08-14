"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { RefreshCw } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useBrokerageProgressiveDashboard } from "@/hooks/useBrokerageProgressiveDashboard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import {
  clientCumulativeOption,
  monthlyServicesOption,
  newClientsOption,
  repTrendOption,
} from "@/components/brokerage/charts/options";
import type { BrokerageMode, BrokerageShipmentRow, BrokerageTab } from "@/types/brokerage";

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

function LineaBadge({ linea }: { linea: string | null | undefined }) {
  const l = (linea || "").toUpperCase();
  const cls =
    l === "LTL"
      ? "bg-blue-500/20 text-blue-300"
      : l === "FTL"
        ? "bg-orange-500/20 text-orange-300"
        : "bg-white/10 text-quick-gray-light";
  return <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${cls}`}>{l || "—"}</span>;
}

function KpiCard({
  label,
  value,
  sub,
  tone = "default",
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: "default" | "green" | "amber" | "red";
}) {
  const toneCls =
    tone === "green"
      ? "text-emerald-400"
      : tone === "amber"
        ? "text-amber-400"
        : tone === "red"
          ? "text-red-400"
          : "text-white";
  return (
    <div className="glass-card border border-quick-yellow/15 p-4">
      <p className="text-[10px] font-bold uppercase tracking-wider text-quick-gray-light">{label}</p>
      <p className={`mt-2 font-display text-2xl font-bold tabular-nums ${toneCls}`}>{value}</p>
      {sub ? <p className="mt-1 text-xs text-quick-gray-light">{sub}</p> : null}
    </div>
  );
}

function ShipmentTable({
  rows,
  variant,
  emptyLabel,
}: {
  rows: BrokerageShipmentRow[];
  variant: "booking" | "transit";
  emptyLabel: string;
}) {
  if (!rows.length) {
    return <p className="px-4 py-8 text-center text-sm text-quick-gray-light">{emptyLabel}</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="fin-table min-w-[1100px] w-full text-left text-xs">
        <thead>
          <tr>
            <th>BOL#</th>
            {variant === "booking" ? <th>Fecha</th> : null}
            <th>Est. PU</th>
            {variant === "booking" ? <th>Días</th> : <th>Due</th>}
            <th>Línea</th>
            <th>Comercial</th>
            <th>Third Party</th>
            <th>Lane</th>
            <th>Estado</th>
            <th>Tarifa</th>
            <th>Costo</th>
            <th>Utilidad</th>
            <th>Profit %</th>
            {variant === "transit" ? <th>Carrier</th> : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.bolId}-${r.bolNumber}`}>
              <td>{r.bolNumber || r.bolId}</td>
              {variant === "booking" ? <td>{r.date || "—"}</td> : null}
              <td>{r.estPuDate || "—"}</td>
              {variant === "booking" ? (
                <td>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      r.daysPending > 30
                        ? "bg-red-500/20 text-red-300"
                        : r.daysPending >= 7
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-emerald-500/20 text-emerald-300"
                    }`}
                  >
                    {fmtNum(r.daysPending)} d
                  </span>
                </td>
              ) : (
                <td>{r.dueDate || "—"}</td>
              )}
              <td>
                <LineaBadge linea={r.linea} />
              </td>
              <td>{r.comercial || "—"}</td>
              <td>{r.thirdParty || "—"}</td>
              <td>{r.lane || "—"}</td>
              <td>{r.estado || "—"}</td>
              <td>{fmtUsd2(r.billTo)}</td>
              <td>
                {r.noCost ? (
                  <span className="text-red-300">Sin costo</span>
                ) : (
                  <span>
                    {fmtUsd2(r.cost)}{" "}
                    <span className="text-[10px] text-quick-gray-light">
                      {r.costSource === "Estimado" ? "Est." : "Real"}
                    </span>
                  </span>
                )}
              </td>
              <td className={(r.marginUsd ?? 0) >= 0 ? "text-emerald-300" : "text-red-300"}>
                {r.noCost ? "—" : fmtUsd2(r.marginUsd)}
              </td>
              <td className={(r.marginPct ?? 0) >= 0 ? "text-emerald-300" : "text-red-300"}>
                {r.noCost ? "—" : fmtPct(r.marginPct)}
              </td>
              {variant === "transit" ? <td>{r.carrier || "—"}</td> : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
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
          {t("brokerage.retry")}
        </button>
      </div>
    );
  }

  const summary = data?.summary;
  const tables = data?.tables;
  const contentOpacity = refreshing ? "opacity-70 transition-opacity" : "opacity-100 transition-opacity";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {(["ALL", "LTL", "FTL"] as BrokerageMode[]).map((mode) => {
            const active = filters?.mode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => handleFilterChange({ mode })}
                className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                  active
                    ? mode === "LTL"
                      ? "border-blue-400 bg-blue-500/20 text-blue-200"
                      : mode === "FTL"
                        ? "border-orange-400 bg-orange-500/20 text-orange-200"
                        : "border-quick-yellow bg-quick-yellow/20 text-quick-yellow"
                    : "border-white/10 bg-white/5 text-quick-gray-light hover:border-white/20"
                }`}
              >
                {mode === "ALL" ? t("brokerage.filters.allModes") : mode}
              </button>
            );
          })}
          <select
            className="rounded-lg border border-white/10 bg-quick-black/60 px-3 py-1.5 text-xs text-white"
            value={filters?.comercial ?? "ALL"}
            onChange={(e) => handleFilterChange({ comercial: e.target.value })}
          >
            <option value="ALL">{t("brokerage.filters.allComerciales")}</option>
            {(meta?.comerciales ?? []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-3 text-xs text-quick-gray-light">
          <span>
            {t("brokerage.meta.rows")}: {fmtNum(meta?.rowCount ?? 0)}
            {meta?.dateFrom && meta?.dateTo ? ` · ${meta.dateFrom} → ${meta.dateTo}` : ""}
          </span>
          <button
            type="button"
            onClick={() => refresh()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-quick-yellow/30 px-2.5 py-1.5 text-quick-yellow hover:bg-quick-yellow/10"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            {t("brokerage.refresh")}
          </button>
        </div>
      </div>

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
          <div className="space-y-6">
            <div className="rounded-xl border border-quick-yellow/20 bg-gradient-to-r from-quick-gray-dark to-quick-black px-5 py-4 text-sm text-white">
              {summary.insight}
            </div>
            <div>
              <h3 className="mb-3 font-display text-sm font-bold uppercase tracking-wider text-white">
                {t("brokerage.resumen.performance")}
              </h3>
              <div className="grid gap-3 md:grid-cols-3">
                <KpiCard label={t("brokerage.resumen.facturado")} value={fmtUsd(summary.facturado)} />
                <KpiCard label={t("brokerage.resumen.promedio")} value={fmtUsd(summary.promedioMensual)} />
                <KpiCard
                  label={t("brokerage.resumen.margen")}
                  value={fmtPct(summary.margenPct)}
                  tone="green"
                />
              </div>
            </div>
            <ChartCard title={t("brokerage.resumen.monthlyTitle")} subtitle={t("brokerage.resumen.monthlyNote")}>
              {monthlyOption ? <LazyEChart option={monthlyOption} height={300} /> : null}
            </ChartCard>
            {data?.charts?.monthlyServices.table.length ? (
              <div className="glass-card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="fin-table w-full min-w-[640px] text-left text-xs">
                    <thead>
                      <tr>
                        <th>Mes</th>
                        <th># LTL</th>
                        <th>USD LTL</th>
                        <th># FTL</th>
                        <th>USD FTL</th>
                        <th># Total</th>
                        <th>USD Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.charts.monthlyServices.table.map((row) => (
                        <tr key={row.month}>
                          <td>{row.label}</td>
                          <td>{fmtNum(row.ltlCount)}</td>
                          <td>{fmtUsd(row.ltlUsd)}</td>
                          <td>{fmtNum(row.ftlCount)}</td>
                          <td>{fmtUsd(row.ftlUsd)}</td>
                          <td>{fmtNum(row.totalCount)}</td>
                          <td>{fmtUsd(row.totalUsd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : null}
            <div className="grid gap-6 lg:grid-cols-2">
              <div>
                <h3 className="mb-3 font-display text-sm font-bold uppercase tracking-wider text-white">
                  {t("brokerage.resumen.funnel")}
                </h3>
                <p className="mb-2 text-xs text-amber-300">{t("brokerage.resumen.funnelNote")}</p>
                <div className="glass-card overflow-hidden">
                  <table className="fin-table w-full text-left text-xs">
                    <thead>
                      <tr>
                        <th>Etapa</th>
                        <th>#</th>
                        <th>USD</th>
                        <th>%</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.funnel.map((f) => (
                        <tr key={f.etapa}>
                          <td>{f.etapa}</td>
                          <td>{fmtNum(f.count)}</td>
                          <td>{fmtUsd(f.usd)}</td>
                          <td>{fmtPct(f.pct)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="space-y-4">
                <h3 className="font-display text-sm font-bold uppercase tracking-wider text-white">
                  {t("brokerage.resumen.alerts")}
                </h3>
                <div className="grid grid-cols-2 gap-3">
                  <KpiCard
                    label={t("brokerage.resumen.pendBooking")}
                    value={fmtNum(summary.pendientesBooking)}
                    tone="red"
                  />
                  <KpiCard
                    label={t("brokerage.resumen.oldest")}
                    value={fmtNum(summary.masAntiguoDias)}
                    tone="red"
                  />
                  <KpiCard label={t("brokerage.resumen.inTransit")} value={fmtNum(summary.enTransito)} />
                  <KpiCard
                    label={t("brokerage.resumen.canceled")}
                    value={fmtNum(summary.cancelados)}
                    tone="amber"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <KpiCard label={t("brokerage.resumen.clients")} value={fmtNum(summary.clientesActivos)} />
                  <KpiCard
                    label={t("brokerage.resumen.top5")}
                    value={fmtPct(summary.top5Pct)}
                    tone="amber"
                  />
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {tab === "booking" && tables ? (
          <div className="space-y-4">
            <div className="grid gap-3 md:grid-cols-3">
              <KpiCard label={t("brokerage.booking.count")} value={fmtNum(tables.booking.count)} tone="red" />
              <KpiCard label={t("brokerage.booking.usdRisk")} value={fmtUsd(tables.booking.usdRisk)} tone="red" />
              <KpiCard
                label={t("brokerage.booking.utilidad")}
                value={fmtUsd(tables.booking.utilidadPotencial)}
                tone="amber"
              />
            </div>
            <div className="glass-card overflow-hidden">
              <ShipmentTable
                rows={tables.booking.rows}
                variant="booking"
                emptyLabel={t("brokerage.booking.empty")}
              />
            </div>
          </div>
        ) : null}

        {tab === "transito" && tables ? (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleFilterChange({ transitStatus: "ALL" })}
                className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${
                  (filters?.transitStatus ?? "ALL") === "ALL"
                    ? "border-quick-yellow bg-quick-yellow/15 text-quick-yellow"
                    : "border-white/10 text-quick-gray-light"
                }`}
              >
                {t("brokerage.filters.allStatuses")} · {fmtNum(tables.transit.totalCount)}
              </button>
              {tables.transit.statusFilters.map((st) => (
                <button
                  key={st.status}
                  type="button"
                  onClick={() => handleFilterChange({ transitStatus: st.status })}
                  className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${
                    filters?.transitStatus === st.status
                      ? "border-quick-yellow bg-quick-yellow/15 text-quick-yellow"
                      : "border-white/10 text-quick-gray-light"
                  }`}
                >
                  {st.status} · {fmtNum(st.count)}
                </button>
              ))}
            </div>
            <div className="glass-card overflow-hidden">
              <ShipmentTable
                rows={tables.transit.rows}
                variant="transit"
                emptyLabel={t("brokerage.transit.empty")}
              />
            </div>
          </div>
        ) : null}

        {tab === "clientes" && tables ? (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <select
                className="rounded-lg border border-white/10 bg-quick-black/60 px-3 py-1.5 text-xs text-white"
                value={filters?.client ?? "ALL"}
                onChange={(e) => handleFilterChange({ client: e.target.value })}
              >
                <option value="ALL">{t("brokerage.filters.allClients")}</option>
                {(meta?.clientes ?? []).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            {(filters?.client ?? "ALL") === "ALL" ? (
              <>
                <div className="grid gap-3 md:grid-cols-3">
                  <KpiCard label={t("brokerage.clients.count")} value={fmtNum(tables.clients.count)} />
                  <KpiCard
                    label={t("brokerage.clients.top5")}
                    value={fmtPct(tables.clients.top5Pct)}
                    tone="amber"
                  />
                  <KpiCard
                    label={t("brokerage.clients.top10")}
                    value={fmtPct(tables.clients.top10Pct)}
                    tone="amber"
                  />
                </div>
                <div className="glass-card overflow-hidden">
                  <div className="overflow-x-auto">
                    <table className="fin-table w-full min-w-[800px] text-left text-xs">
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Cliente</th>
                          <th>Línea</th>
                          <th>Comercial</th>
                          <th># Servicios</th>
                          <th>USD</th>
                          <th>%</th>
                          <th>% Acum.</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tables.clients.ranking.map((row, idx) => (
                          <tr key={row.client}>
                            <td>{idx + 1}</td>
                            <td>
                              <button
                                type="button"
                                className="text-quick-yellow hover:underline"
                                onClick={() => handleFilterChange({ client: row.client })}
                              >
                                {row.client}
                              </button>
                            </td>
                            <td>
                              <LineaBadge linea={row.linea} />
                            </td>
                            <td>{row.comercial}</td>
                            <td>{fmtNum(row.count)}</td>
                            <td>{fmtUsd(row.usd)}</td>
                            <td>{fmtPct(row.pct)}</td>
                            <td>{fmtPct(row.cumPct)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            ) : tables.clients.detail ? (
              <div className="space-y-4">
                <div className="grid gap-3 md:grid-cols-4">
                  <KpiCard
                    label={t("brokerage.clients.detailUsd")}
                    value={fmtUsd(tables.clients.detail.usd)}
                    sub={`${fmtNum(tables.clients.detail.count)} servicios`}
                  />
                  <KpiCard
                    label={t("brokerage.clients.detailMargin")}
                    value={fmtPct(tables.clients.detail.margenPct)}
                    tone="green"
                  />
                  <KpiCard
                    label={t("brokerage.clients.detailRep")}
                    value={tables.clients.detail.comercialPrincipal}
                  />
                  <KpiCard
                    label={t("brokerage.clients.detailAge")}
                    value={tables.clients.detail.antiguedad || "—"}
                    tone="amber"
                  />
                </div>
                <div className="grid gap-4 lg:grid-cols-2">
                  <ChartCard title={t("brokerage.clients.cumulative")}>
                    {clientCum ? <LazyEChart option={clientCum} height={260} /> : null}
                  </ChartCard>
                  <div className="glass-card overflow-hidden">
                    <table className="fin-table w-full text-left text-xs">
                      <thead>
                        <tr>
                          <th>Línea</th>
                          <th>#</th>
                          <th>USD</th>
                          <th>Margen %</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tables.clients.detail.byLinea.map((row) => (
                          <tr key={row.linea}>
                            <td>
                              <LineaBadge linea={row.linea} />
                            </td>
                            <td>{fmtNum(row.count)}</td>
                            <td>{fmtUsd(row.usd)}</td>
                            <td>{fmtPct(row.margenPct)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}

        {tab === "comercial" && tables ? (
          <div className="space-y-6">
            <p className="text-xs text-amber-300">{t("brokerage.ranking.note")}</p>
            <div className="glass-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="fin-table w-full min-w-[800px] text-left text-xs">
                  <thead>
                    <tr>
                      <th>Comercial</th>
                      <th>Línea</th>
                      <th>#</th>
                      <th>USD</th>
                      <th>Margen $</th>
                      <th>Margen %</th>
                      <th>Ticket</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tables.ranking.reps.map((row) => (
                      <tr key={`${row.comercial}-${row.linea}`}>
                        <td>{row.comercial}</td>
                        <td>
                          <LineaBadge linea={row.linea} />
                        </td>
                        <td>{fmtNum(row.count)}</td>
                        <td>{fmtUsd(row.usd)}</td>
                        <td>{fmtUsd(row.margenUsd)}</td>
                        <td>{fmtPct(row.margenPct)}</td>
                        <td>{fmtUsd(row.ticketProm)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <ChartCard title={t("brokerage.ranking.trendTitle")}>
              {repTrend ? <LazyEChart option={repTrend} height={320} /> : null}
            </ChartCard>
            <ChartCard title={t("brokerage.ranking.newClientsTitle")}>
              {newClientsChart ? <LazyEChart option={newClientsChart} height={240} /> : null}
            </ChartCard>
            <div className="glass-card overflow-hidden">
              <div className="border-b border-white/5 px-4 py-3 text-sm font-semibold text-white">
                {t("brokerage.ranking.newClientsList")} ({tables.ranking.lastMonthWithData || "—"})
              </div>
              <div className="overflow-x-auto">
                <table className="fin-table w-full min-w-[700px] text-left text-xs">
                  <thead>
                    <tr>
                      <th>Cliente</th>
                      <th>Línea</th>
                      <th>Comercial</th>
                      <th>Primer servicio</th>
                      <th>USD</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tables.ranking.newClients.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="py-6 text-center text-quick-gray-light">
                          {t("brokerage.ranking.noNewClients")}
                        </td>
                      </tr>
                    ) : (
                      tables.ranking.newClients.map((row) => (
                        <tr key={`${row.client}-${row.firstDate}`}>
                          <td>{row.client}</td>
                          <td>
                            <LineaBadge linea={row.linea} />
                          </td>
                          <td>{row.comercial || "—"}</td>
                          <td>{row.firstDate || "—"}</td>
                          <td>{fmtUsd2(row.usd)}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
