"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { CircleCheck, Clock, Percent, Receipt, Sigma, Target, TrendingUp, User, UserPlus, Users } from "lucide-react";
import { apiGetFinanceTable } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatRelativeTime } from "@/lib/formatRelativeTime";
import { Button } from "@/shared/ui/button";
import { KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";
import { RefreshIndicator } from "@/shared/ui/refresh-indicator";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import type { FinanceFilterState, FinanceTableKey } from "@/types/finance";
import { useFinanceProgressiveDashboard } from "@/features/finance/hooks/use-finance-dashboard";
import {
  BDM_PASTELS,
  cabinaBdmOption,
  cabinaBlHeatmapOption,
  cabinaCustomerHeatmapOption,
  cabinaMonthlyOption,
  type YtdBlHeatmapView,
} from "@/features/finance/charts/cabina-options";
import { ChartPanel } from "@/features/finance/components/ChartPanel";
import { FinanceAlertsPanel } from "@/features/finance/components/FinanceAlertsPanel";
import { FinanceFiltersBar } from "@/features/finance/components/FinanceFiltersBar";
import { FinanceUpdateGuide } from "@/features/finance/components/FinanceUpdateGuide";
import { LazyFinanceTable } from "@/features/finance/components/LazyFinanceTable";
import { CardRow, MetricCard } from "@/features/finance/components/MetricCard";
import { SectionRefresh } from "@/features/finance/components/SectionRefresh";
import { StaticFinanceTable } from "@/features/finance/components/StaticFinanceTable";
import { blIcon } from "@/features/finance/model/icons";
import {
  avgGrowthLabel,
  complianceTone,
  budgetComplianceLine,
  compactUsd,
  formatPct,
  formatUsd,
  isTotalCard,
  rankingStatusLabel,
  statusTone,
} from "@/features/finance/model/format";
import { ComplianceGauges } from "@/features/finance/components/ComplianceGauges";


export default function FinancesDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [filtersOpen, setFiltersOpen] = useState(true);
  const [invoicedHeatmapView, setInvoicedHeatmapView] = useState<YtdBlHeatmapView>("summary");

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
  } = useFinanceProgressiveDashboard(isAuthenticated, !authLoading);

  const fetchTablePage = useCallback(
    (f: FinanceFilterState, table: FinanceTableKey, page: number, pageSize: number, signal: AbortSignal) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetFinanceTable(null, f, table, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";
  const monthlyOption = useMemo(
    () => (data?.ytdMonthlyTotal?.months.length ? cabinaMonthlyOption(data.ytdMonthlyTotal) : null),
    [data?.ytdMonthlyTotal],
  );
  const heatmapOption = useMemo(
    () => (data?.ytdBlHeatmap?.blLabels.length ? cabinaBlHeatmapOption(data.ytdBlHeatmap, invoicedHeatmapView) : null),
    [data?.ytdBlHeatmap, invoicedHeatmapView],
  );
  const customerHeatmapOption = useMemo(
    () => (data?.customerBlHeatmap?.blLabels.length ? cabinaCustomerHeatmapOption(data.customerBlHeatmap) : null),
    [data?.customerBlHeatmap],
  );
  const commercialOption = useMemo(
    () =>
      data?.commercialYtdGrouped?.series.length
        ? cabinaBdmOption(data.commercialYtdGrouped, "Commercial sales ($K)", false)
        : null,
    [data?.commercialYtdGrouped],
  );
  const newCustomerOption = useMemo(
    () =>
      data?.newCustomerYtdGrouped?.series.length
        ? cabinaBdmOption(data.newCustomerYtdGrouped, "New sales ($K)", true)
        : null,
    [data?.newCustomerYtdGrouped],
  );

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const monthlyLegend = [
    { label: t("finance.board.legendInvoiced"), swatch: "bg-cabina-t1" },
    { label: t("finance.board.legendForecast"), swatch: "bg-cabina-t3" },
    { label: t("finance.board.legendTrend"), swatch: "!h-px !bg-transparent border-t border-dashed border-cabina-chart-compare" },
    { label: t("finance.board.legendCompliance"), swatch: "bg-cabina-chart-trend" },
  ];
  const latestCompliance = [...(data?.ytdMonthlyTotal?.compliancePct ?? [])].reverse().find((value) => value != null);
  const monthlyDescription = `${t("finance.board.monthlyTitle")}. ${t("finance.board.legendCompliance")} ${formatPct(latestCompliance ?? null)}`;
  const hasCustomers =
    (data?.customerCards?.length ?? 0) > 0 ||
    (data?.customersMeta?.totalRows ?? 0) > 0 ||
    (data?.momCustomersMeta?.totalRows ?? 0) > 0 ||
    (data?.inactiveCustomersMeta?.totalRows ?? 0) > 0;
  const alertCount = typeof data?.alertCount === "number" ? data.alertCount : null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("finance.title")}
        subtitle={t("finance.subtitle")}
        dataAsOfLabel={dataUpdatedAt ? t("platformChrome.dataAsOf") : undefined}
        dataAsOf={dataUpdatedAt ? formatRelativeTime(dataUpdatedAt) : undefined}
        actions={
          <Button variant="secondary" busy={loading || refreshing} onClick={() => refresh()} aria-label={t("finance.board.refresh")}>
            {t("finance.board.refresh")}
          </Button>
        }
      />
      <FinanceFiltersBar
        meta={meta}
        year={filters.year}
        month={filters.month}
        businessLine={filters.businessLine}
        open={filtersOpen}
        onOpenChange={setFiltersOpen}
        onChange={handleFilterChange}
        status={meta?.dataStatus}
      />
      <FinanceUpdateGuide />
      {(refreshing || (loading && data)) && <RefreshIndicator phase={phase} label={t("finance.board.recalculating")} />}
      {loading && !data ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
        </div>
      ) : null}
      {error && !data ? (
        <ErrorState title={t("finance.board.loadError")} detail={error} retryLabel={t("finance.board.retry")} onRetry={() => refresh()} />
      ) : null}
      {error && data ? (
        <ErrorState title={t("finance.board.loadError")} detail={error} retryLabel={t("finance.board.retry")} onRetry={() => refresh()} />
      ) : null}
      {data?.empty && !data.ytdBlCards?.length ? (
        <EmptyState title={t("finance.board.emptyTitle")} detail={data.message ?? t("finance.board.emptyDetail")} />
      ) : null}

      {data ? (
        <div className={refreshing ? "opacity-80" : undefined}>
          {data.complianceGauges ? (
            <div className="mt-4">
              <ComplianceGauges gauges={data.complianceGauges} />
            </div>
          ) : null}

          {data.compliance ? (
            <section className="mt-6">
              <SectionTitle
                title={t("finance.budgetCompliance")}
                actions={
                  <SectionRefresh
                    title={t("finance.budgetCompliance")}
                    updatedAt={zoneTimestamps.summary}
                    refreshing={zoneRefreshing === "summary"}
                    onRefresh={() => refreshZone("summary")}
                  />
                }
              />
              <CardRow>
                <MetricCard title={t("finance.board.totalBudget")} value={compactUsd(data.compliance.totalBudget)} fullValue={formatUsd(data.compliance.totalBudget)} icon={Target} tone="y" />
                <MetricCard title={t("finance.board.totalInvoiced")} value={compactUsd(data.compliance.totalInvoiced)} fullValue={formatUsd(data.compliance.totalInvoiced)} icon={Receipt} tone="n" />
                <MetricCard title={t("finance.board.inProgress")} value={compactUsd(data.compliance.totalInProgress)} fullValue={formatUsd(data.compliance.totalInProgress)} icon={Clock} tone="n" />
                <MetricCard title={t("finance.board.totalExecuted")} value={compactUsd(data.compliance.totalExecuted)} fullValue={formatUsd(data.compliance.totalExecuted)} icon={CircleCheck} tone="n" />
                <MetricCard title={t("finance.board.closingForecast")} value={compactUsd(data.compliance.closingForecast)} fullValue={formatUsd(data.compliance.closingForecast)} icon={TrendingUp} tone="n" />
                <MetricCard title={t("finance.board.complForecast")} value={formatPct(data.compliance.complianceForecastPct)} icon={Percent} tone="y" />
              </CardRow>
              {data.complianceBlTable && data.complianceBlTable.rows.length > 0 ? (
                <StaticFinanceTable
                  title={t("finance.board.complianceByLine")}
                  columns={data.complianceBlTable.columns}
                  rows={data.complianceBlTable.rows}
                  growthStatus={data.complianceBlTable.growthStatus}
                  complianceStatus={data.complianceBlTable.complianceStatus}
                />
              ) : (
                <EmptyState title={t("finance.board.tableEmptyTitle")} detail={t("finance.board.tableEmptyDetail")} />
              )}
              <div className="mt-6">
              <SectionTitle title={t("finance.alerts.title")} count={alertCount != null && alertCount > 0 ? String(alertCount) : undefined} />
              <p className="mb-3 text-[13px] text-cabina-t2">{t("finance.alerts.subtitle")}</p>
              {alertCount != null && alertCount > 0 ? (
                <FinanceAlertsPanel
                  pendingReviewRows={data.pendingReviewMeta?.totalRows ?? 0}
                  missingBdmRows={data.missingBdmMeta?.totalRows ?? 0}
                  negativeIncomeRows={data.negativeIncomeMeta?.totalRows ?? 0}
                  filters={appliedFilters}
                  fetchPage={fetchTablePage}
                />
              ) : phase === "tables_meta" || phase === "done" ? (
                <EmptyState title={t("finance.board.noAlerts")} detail={t("finance.board.noAlertsDetail")} />
              ) : (
                <BlockSkeleton />
              )}
              </div>
            </section>
          ) : null}

          <section className="mt-6">
            <SectionTitle
              title={t("finance.ytdAccumulated")}
              actions={
                <SectionRefresh
                  title={t("finance.ytdAccumulated")}
                  updatedAt={zoneTimestamps.charts}
                  refreshing={zoneRefreshing === "charts"}
                  onRefresh={() => refreshZone("charts")}
                />
              }
            />
            {!chartsReady && (data.ytdBlCards?.length ?? 0) === 0 ? (
              <div className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-4">
                <KpiCardSkeleton />
                <KpiCardSkeleton />
                <KpiCardSkeleton />
                <KpiCardSkeleton />
              </div>
            ) : (data.ytdBlCards?.length ?? 0) > 0 ? (
              <CardRow>
                {data.ytdBlCards!.map((card) => (
                  <MetricCard
                    key={card.bl}
                    title={card.bl}
                    value={formatUsd(card.amount)}
                    icon={blIcon(card.bl)}
                    tone={complianceTone(card.budgetComplianceStatus) ?? "n"}
                    statusLabel={t("finance.complAccBud")}
                    lines={[budgetComplianceLine(card.budgetCompliancePct)]}
                  />
                ))}
                {data.ytdTotal ? (
                  <MetricCard
                    title="TOTAL"
                    value={formatUsd(data.ytdTotal.amount)}
                    icon={Sigma}
                    tone={complianceTone(data.ytdTotal.budgetComplianceStatus) ?? "n"}
                    statusLabel={t("finance.complAccBud")}
                    lines={[budgetComplianceLine(data.ytdTotal.budgetCompliancePct)]}
                  />
                ) : null}
              </CardRow>
            ) : (
              <EmptyState title={t("finance.board.emptyTitle")} detail={t("finance.board.emptyDetail")} />
            )}
            <div className="mt-3 flex flex-col gap-3">
              <ChartPanel
                title={t("finance.board.monthlyTitle")}
                legend={monthlyLegend}
                option={monthlyOption}
                state={!chartsReady ? "loading" : monthlyOption ? "ready" : "empty"}
                emptyTitle={t("finance.board.noMonthly")}
                emptyDetail={t("finance.board.noMonthlyDetail")}
                description={monthlyDescription}
              />
              <ChartPanel
                title={t("finance.board.heatmapTitle")}
                subtitle={invoicedHeatmapView === "clients" ? t("finance.board.heatmapClientsHint") : undefined}
                extra={
                  <SegmentedControl
                    label={t("finance.board.heatmapTitle")}
                    value={invoicedHeatmapView}
                    options={[
                      { id: "summary", label: t("finance.board.summary") },
                      { id: "clients", label: t("finance.board.clients") },
                    ]}
                    onChange={(id) => setInvoicedHeatmapView(id as YtdBlHeatmapView)}
                  />
                }
                option={heatmapOption}
                height={360}
                state={!chartsReady ? "loading" : heatmapOption ? "ready" : "empty"}
                emptyTitle={t("finance.board.noHeatmap")}
                emptyDetail={t("finance.board.noHeatmapDetail")}
                description={t("finance.board.heatmapTitle")}
              />
              {data.ytdExecutedTable && data.ytdExecutedTable.rows.length > 0 ? (
                <StaticFinanceTable
                  title={t("finance.board.ytdTable")}
                  showTitle
                  columns={data.ytdExecutedTable.columns}
                  rows={data.ytdExecutedTable.rows}
                  growthStatus={data.ytdExecutedTable.growthStatus}
                  complianceStatus={data.ytdExecutedTable.complianceStatus}
                  downloadFilename="finance-ytd-executed.csv"
                />
              ) : null}
            </div>
          </section>

          {(data.commercialBdmCards?.length ?? 0) > 0 ? (
            <section className="mt-6">
              <SectionTitle title={t("finance.commercialYtd")} />
              <CardRow>
                {data.commercialBdmCards!.map((card) => (
                  <MetricCard
                    key={card.label}
                    title={card.label}
                    value={formatUsd(card.amount)}
                    icon={User}
                    tone={statusTone(card.accentColor)}
                    statusLabel={rankingStatusLabel(card.accentColor, t)}
                    lines={[
                      card.avgMonthly != null ? `Avg. monthly: ${formatUsd(card.avgMonthly)}` : "",
                      avgGrowthLabel(card.avgGrowthPct ?? null),
                    ].filter(Boolean)}
                    growthStatus={card.avgGrowthStatus}
                  />
                ))}
              </CardRow>
              {commercialOption ? (
                <ChartPanel
                  title={t("finance.commercialYtd")}
                  legend={(data.commercialYtdGrouped?.series ?? []).map((series, index) => ({
                    label: series.name,
                    color: BDM_PASTELS[index % BDM_PASTELS.length],
                  }))}
                  option={commercialOption}
                  state="ready"
                  emptyTitle={t("finance.board.noMonthly")}
                  emptyDetail={t("finance.board.noMonthlyDetail")}
                  description={t("finance.commercialYtd")}
                />
              ) : null}
              {(data.commercialYtdMeta?.totalRows ?? 0) > 0 ? (
                <div className="mt-3">
                  <LazyFinanceTable
                    title={t("finance.board.commercialTable")}
                    totalRows={data.commercialYtdMeta!.totalRows}
                    filters={appliedFilters}
                    table="commercial_ytd"
                    fetchPage={fetchTablePage}
                    fixed
                  />
                </div>
              ) : null}
            </section>
          ) : null}

          {(data.newCustomerBdmCards?.length ?? 0) > 0 ? (
            <section className="mt-6">
              <SectionTitle title={t("finance.newCustomers")} />
              <CardRow>
                {data.newCustomerBdmCards!.map((card) => (
                  <MetricCard
                    key={card.label}
                    title={card.label}
                    value={formatUsd(card.amount)}
                    icon={UserPlus}
                    tone={statusTone(card.accentColor)}
                    statusLabel={rankingStatusLabel(card.accentColor, t)}
                    lines={[
                      card.newCustomersCount != null ? `New customers: ${card.newCustomersCount.toLocaleString()}` : "",
                      card.avgMonthlyAmount != null ? `Avg. monthly: ${formatUsd(card.avgMonthlyAmount)}` : "",
                    ].filter(Boolean)}
                  />
                ))}
              </CardRow>
              {newCustomerOption ? (
                <ChartPanel
                  title={t("finance.board.newChart")}
                  legend={(data.newCustomerYtdGrouped?.series ?? []).map((series, index) => ({
                    label: series.name,
                    color: BDM_PASTELS[index % BDM_PASTELS.length],
                  }))}
                  option={newCustomerOption}
                  state="ready"
                  emptyTitle={t("finance.board.noMonthly")}
                  emptyDetail={t("finance.board.noMonthlyDetail")}
                  description={t("finance.board.newChart")}
                />
              ) : null}
              <div className="mt-3 flex flex-col gap-3">
                {(data.newCustomerYtdMeta?.totalRows ?? 0) > 0 ? (
                  <LazyFinanceTable title={t("finance.board.newTable")} totalRows={data.newCustomerYtdMeta!.totalRows} filters={appliedFilters} table="newcustomer_ytd" fetchPage={fetchTablePage} fixed />
                ) : null}
                {(data.newCustomerDetailMeta?.totalRows ?? 0) > 0 ? (
                  <LazyFinanceTable title={t("finance.board.newDetail")} totalRows={data.newCustomerDetailMeta!.totalRows} filters={appliedFilters} table="newcustomer_detail" fetchPage={fetchTablePage} />
                ) : null}
              </div>
            </section>
          ) : null}

          {hasCustomers ? (
            <section className="mt-6">
              <SectionTitle title={t("finance.customers")} />
              {(data.customerCards?.length ?? 0) > 0 ? (
                <CardRow>
                  {data.customerCards!.map((card) => (
                    <MetricCard
                      key={card.label}
                      title={card.label}
                      value={card.value}
                      icon={isTotalCard(card.label) ? Users : blIcon(card.label)}
                      tone={isTotalCard(card.label) ? "n" : statusTone(card.accentColor)}
                      statusLabel={isTotalCard(card.label) ? undefined : rankingStatusLabel(card.accentColor, t)}
                    />
                  ))}
                </CardRow>
              ) : null}
              {(data.customerCards?.length ?? 0) > 0 ? (
                <ChartPanel
                  title={t("finance.board.customersChart")}
                  subtitle={t("finance.board.customersHint")}
                  option={customerHeatmapOption}
                  state={!chartsReady ? "loading" : customerHeatmapOption ? "ready" : "empty"}
                  emptyTitle={t("finance.board.noCustomers")}
                  emptyDetail={t("finance.board.noHeatmapDetail")}
                  description={t("finance.board.customersChart")}
                />
              ) : null}
              <div className="mt-3 flex flex-col gap-3">
                {(data.momCustomersMeta?.totalRows ?? 0) > 0 ? (
                  <LazyFinanceTable title={t("finance.board.mom")} totalRows={data.momCustomersMeta!.totalRows} filters={appliedFilters} table="mom_customers" fetchPage={fetchTablePage} />
                ) : null}
                {(data.inactiveCustomersMeta?.totalRows ?? 0) > 0 ? (
                  <LazyFinanceTable title={t("finance.board.inactive")} totalRows={data.inactiveCustomersMeta!.totalRows} filters={appliedFilters} table="inactive_customers" fetchPage={fetchTablePage} />
                ) : null}
                {(data.customersMeta?.totalRows ?? 0) > 0 ? (
                  <LazyFinanceTable title={t("finance.board.customerSummary")} totalRows={data.customersMeta!.totalRows} filters={appliedFilters} table="customers" fetchPage={fetchTablePage} />
                ) : null}
              </div>
            </section>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
