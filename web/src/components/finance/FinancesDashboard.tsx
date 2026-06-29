"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  apiGetFinanceTable,
} from "@/lib/api";
import { useFinanceProgressiveDashboard } from "@/hooks/useFinanceProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import FinanceFiltersPanel from "@/components/finance/FinanceFiltersPanel";
import FinanceMetricCard, { avgGrowthLabel, formatUsd, FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import FinanceComplianceTable from "@/components/finance/FinanceComplianceTable";
import ComplianceGauges from "@/components/finance/ComplianceGauges";
import LazyFinanceTable from "@/components/finance/LazyFinanceTable";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionHeader from "@/components/kpi/KpiSectionHeader";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import {
  bdmGroupedBarOption,
  quotesWonHistoryOption,
  ytdBlHeatmapOption,
  ytdMonthlyTotalOption,
} from "@/components/finance/charts/options";
import { formatPct } from "@/lib/kpiFormat";
import type { FinanceDashboard, FinanceFilterState, FinanceTableKey } from "@/types/finance";

type ChartSection = "ytd" | "quotes";

export default function FinancesDashboard() {
  const { token, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [chartSection, setChartSection] = useState<ChartSection>("ytd");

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
  } = useFinanceProgressiveDashboard(token, !authLoading);

  const fetchTablePage = useCallback(
    (
      f: FinanceFilterState,
      table: FinanceTableKey,
      page: number,
      pageSize: number,
      signal: AbortSignal,
    ) => {
      if (!token) return Promise.reject(new Error("Not authenticated"));
      return apiGetFinanceTable(token, f, table, page, pageSize, signal);
    },
    [token],
  );

  const monthlyOption = useMemo(
    () => (data?.ytdMonthlyTotal?.months.length ? ytdMonthlyTotalOption(data.ytdMonthlyTotal) : null),
    [data?.ytdMonthlyTotal],
  );
  const heatmapOption = useMemo(
    () =>
      data?.ytdBlHeatmap?.blLabels.length ? ytdBlHeatmapOption(data.ytdBlHeatmap) : null,
    [data?.ytdBlHeatmap],
  );
  const quotesOption = useMemo(
    () =>
      data?.quotesWonHistory?.periods.length ? quotesWonHistoryOption(data.quotesWonHistory) : null,
    [data?.quotesWonHistory],
  );
  const commercialOption = useMemo(
    () =>
      data?.commercialYtdGrouped?.series.length
        ? bdmGroupedBarOption(data.commercialYtdGrouped, "Commercial sales ($K)")
        : null,
    [data?.commercialYtdGrouped],
  );
  const newCustomerOption = useMemo(
    () =>
      data?.newCustomerYtdGrouped?.series.length
        ? bdmGroupedBarOption(data.newCustomerYtdGrouped, "New sales ($K)", true)
        : null,
    [data?.newCustomerYtdGrouped],
  );

  const chartsReady = phase === "charts" || phase === "tables_meta" || phase === "done";

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  return (
    <>
      <FinanceFiltersPanel
        meta={meta}
        year={filters.year}
        month={filters.month}
        businessLine={filters.businessLine}
        onChange={handleFilterChange}
        onRefresh={refresh}
        loading={loading || refreshing}
        updatedAt={dataUpdatedAt || zoneTimestamps.summary}
      />

      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label="Recalculating finance analytics…" />
      )}

      {loading && !data && (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      )}

      {error && <div className="glass-card mb-4 border-red-400/30 p-4 text-red-300">{error}</div>}

      {data?.empty && !data.ytdBlCards?.length && (
        <div className="glass-card p-6 text-quick-gray-light">
          {data.message ?? "No finance data for this period."}
        </div>
      )}

      {data && (
        <div
          className="transition-opacity duration-300 ease-out"
          style={{ opacity: refreshing ? 0.85 : 1 }}
        >
          {data.complianceGauges && (
            <div className="mb-4">
              <ComplianceGauges gauges={data.complianceGauges} />
            </div>
          )}

          {data.compliance && (
            <>
              <KpiSectionHeader
                title={t("finance.budgetCompliance")}
                updatedAt={zoneTimestamps.summary}
                onRefresh={() => refreshZone("summary")}
                refreshing={zoneRefreshing === "summary"}
              />
              <FinanceMetricCardRow>
                <FinanceMetricCard title="Total Budget" value={formatUsd(data.compliance.totalBudget)} compact accentColor="#FDD402" />
                <FinanceMetricCard title="Total Invoiced" value={formatUsd(data.compliance.totalInvoiced)} compact accentColor="#4ade80" />
                <FinanceMetricCard title="In Progress" value={formatUsd(data.compliance.totalInProgress)} compact accentColor="#60a5fa" />
                <FinanceMetricCard title="Total Executed" value={formatUsd(data.compliance.totalExecuted)} compact accentColor="#a78bfa" />
                <FinanceMetricCard
                  title="Closing Forecast"
                  value={formatUsd(data.compliance.closingForecast)}
                  compact
                  accentColor="#A5A5A5"
                />
                <FinanceMetricCard
                  title="% Compl. Forecast"
                  value={formatPct(data.compliance.complianceForecastPct)}
                  compact
                  accentColor="#FDD402"
                />
              </FinanceMetricCardRow>
              {data.complianceBlTable && data.complianceBlTable.rows.length > 0 && (
                <FinanceComplianceTable
                  columns={data.complianceBlTable.columns}
                  rows={data.complianceBlTable.rows}
                />
              )}
              {(data.pendingReviewMeta?.totalRows ?? 0) > 0 ||
              (data.missingBdmMeta?.totalRows ?? 0) > 0 ? (
                <div className="flex flex-col gap-3">
                  {(data.pendingReviewMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="Pending Review transactions"
                      totalRows={data.pendingReviewMeta!.totalRows}
                      filters={appliedFilters}
                      table="pending_review"
                      fetchPage={fetchTablePage}
                    />
                  )}
                  {(data.missingBdmMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="Customers without BDM assignment"
                      totalRows={data.missingBdmMeta!.totalRows}
                      filters={appliedFilters}
                      table="missing_bdm"
                      fetchPage={fetchTablePage}
                    />
                  )}
                </div>
              ) : null}
            </>
          )}

          <>
            <KpiSectionHeader
              title={t("finance.charts")}
              updatedAt={zoneTimestamps.charts}
              onRefresh={() => refreshZone("charts")}
              refreshing={zoneRefreshing === "charts"}
            />
            <div className="mb-4 flex flex-wrap gap-2">
              {(
                [
                  { key: "ytd" as const, label: t("finance.chartYtd") },
                  { key: "quotes" as const, label: t("finance.chartQuotes") },
                ] as const
              ).map(({ key, label }) => (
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

            {chartSection === "ytd" && (
              <div className="mb-6 grid gap-4">
                {(data.ytdBlCards?.length ?? 0) > 0 && (
                  <>
                    <SectionTitle>{t("finance.ytdAccumulated")}</SectionTitle>
                    <FinanceMetricCardRow>
                      {data.ytdBlCards!.map((card) => (
                        <FinanceMetricCard
                          key={card.bl}
                          compact
                          title={card.bl}
                          value={formatUsd(card.amount)}
                          accentColor={card.accentColor}
                          lines={[
                            `${card.sharePct.toFixed(1)}%`,
                            avgGrowthLabel(card.avgGrowthPct),
                          ]}
                        />
                      ))}
                      {data.ytdTotal && (
                        <FinanceMetricCard
                          compact
                          title="TOTAL"
                          value={formatUsd(data.ytdTotal.amount)}
                          accentColor="#FFFFFF"
                          lines={["100.0%", avgGrowthLabel(data.ytdTotal.avgGrowthPct)]}
                        />
                      )}
                    </FinanceMetricCardRow>
                  </>
                )}
                {chartsReady ? (
                  <>
                    <ChartCard
                      title="Total Invoiced by Month"
                      subtitle="YTD monthly totals with compliance overlay"
                      height={380}
                      exportFilename="finance-ytd-monthly"
                      empty={!monthlyOption}
                      emptyMessage="No YTD monthly data for this period."
                    >
                      {monthlyOption && (
                        <LazyEChart option={monthlyOption} height={380} skeletonVariant="combo" />
                      )}
                    </ChartCard>
                    <ChartCard
                      title="Invoiced by Business Line"
                      subtitle="Heatmap by BL and month"
                      height={360}
                      exportFilename="finance-ytd-heatmap"
                      empty={!heatmapOption}
                      emptyMessage="No BL heatmap data."
                    >
                      {heatmapOption && (
                        <LazyEChart option={heatmapOption} height={360} skeletonVariant="bar" />
                      )}
                    </ChartCard>
                  </>
                ) : (
                  <div className="flex h-48 items-center justify-center rounded-xl border border-white/10">
                    <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
                  </div>
                )}
              </div>
            )}

            {chartSection === "quotes" && (
              chartsReady ? (
                <ChartCard
                  title="WON Quotes History"
                  subtitle="Monthly WON count and invoice value"
                  height={360}
                  exportFilename="finance-quotes-won"
                  empty={!quotesOption}
                  emptyMessage="No WON quotes history."
                >
                  {quotesOption && (
                    <LazyEChart option={quotesOption} height={360} skeletonVariant="combo" />
                  )}
                </ChartCard>
              ) : (
                <div className="mb-6 flex h-48 items-center justify-center rounded-xl border border-white/10">
                  <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
                </div>
              )
            )}
          </>

          {(data.commercialBdmCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.commercialYtd")}</SectionTitle>
              <FinanceMetricCardRow>
                {data.commercialBdmCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    compact
                    title={card.label}
                    value={formatUsd(card.amount)}
                    accentColor={card.accentColor}
                    lines={[
                      card.avgMonthly != null
                        ? `Avg. monthly: ${formatUsd(card.avgMonthly)}`
                        : "",
                      avgGrowthLabel(card.avgGrowthPct ?? null),
                    ].filter(Boolean)}
                  />
                ))}
              </FinanceMetricCardRow>
              {commercialOption && (
                <div className="mb-6">
                  <ChartCard
                    title="Commercial Performance YTD"
                    subtitle="Sales by BDM and month ($K)"
                    height={380}
                    exportFilename="finance-commercial-ytd"
                  >
                    <LazyEChart option={commercialOption} height={380} skeletonVariant="bar" />
                  </ChartCard>
                </div>
              )}
              {(data.commercialYtdMeta?.totalRows ?? 0) > 0 && (
                <LazyFinanceTable
                  title="Commercial YTD table"
                  totalRows={data.commercialYtdMeta!.totalRows}
                  filters={appliedFilters}
                  table="commercial_ytd"
                  fetchPage={fetchTablePage}
                />
              )}
            </>
          )}

          {(data.newCustomerBdmCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.newCustomers")}</SectionTitle>
              <FinanceMetricCardRow>
                {data.newCustomerBdmCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    compact
                    title={card.label}
                    value={formatUsd(card.amount)}
                    accentColor={card.accentColor}
                    lines={[
                      card.newCustomersCount != null
                        ? `New customers: ${card.newCustomersCount.toLocaleString()}`
                        : "",
                      card.avgMonthlyAmount != null
                        ? `Avg. monthly: ${formatUsd(card.avgMonthlyAmount)}`
                        : "",
                    ].filter(Boolean)}
                  />
                ))}
              </FinanceMetricCardRow>
              {newCustomerOption && (
                <div className="mb-6">
                  <ChartCard
                    title="New Customers YTD"
                    subtitle="New sales by BDM and month ($K)"
                    height={380}
                    exportFilename="finance-newcustomer-ytd"
                  >
                    <LazyEChart option={newCustomerOption} height={380} skeletonVariant="bar" />
                  </ChartCard>
                </div>
              )}
              {(data.newCustomerYtdMeta?.totalRows ?? 0) > 0 ||
              (data.newCustomerDetailMeta?.totalRows ?? 0) > 0 ? (
                <div className="flex flex-col gap-3">
                  {(data.newCustomerYtdMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="New Customers YTD table"
                      totalRows={data.newCustomerYtdMeta!.totalRows}
                      filters={appliedFilters}
                      table="newcustomer_ytd"
                      fetchPage={fetchTablePage}
                    />
                  )}
                  {(data.newCustomerDetailMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="New customers detail"
                      totalRows={data.newCustomerDetailMeta!.totalRows}
                      filters={appliedFilters}
                      table="newcustomer_detail"
                      fetchPage={fetchTablePage}
                    />
                  )}
                </div>
              ) : null}
            </>
          )}

          {(data.customerCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.customers")}</SectionTitle>
              <FinanceMetricCardRow>
                {data.customerCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    compact
                    title={card.label}
                    value={card.value}
                    accentColor={card.accentColor}
                  />
                ))}
              </FinanceMetricCardRow>
              {(data.momCustomersMeta?.totalRows ?? 0) > 0 ||
              (data.inactiveCustomersMeta?.totalRows ?? 0) > 0 ? (
                <div className="flex flex-col gap-3">
                  {(data.momCustomersMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="Month-over-Month Invoiced Customers"
                      totalRows={data.momCustomersMeta!.totalRows}
                      filters={appliedFilters}
                      table="mom_customers"
                      fetchPage={fetchTablePage}
                    />
                  )}
                  {(data.inactiveCustomersMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title="Customers Not Yet Invoiced vs Previous Month"
                      totalRows={data.inactiveCustomersMeta!.totalRows}
                      filters={appliedFilters}
                      table="inactive_customers"
                      fetchPage={fetchTablePage}
                    />
                  )}
                </div>
              ) : null}
            </>
          )}

          {(data.quotesCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.quotes")}</SectionTitle>
              <FinanceMetricCardRow>
                {data.quotesCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    compact
                    title={card.label}
                    value={card.value}
                    accentColor={card.accentColor}
                    subtitle={card.subtitle}
                  />
                ))}
              </FinanceMetricCardRow>
            </>
          )}

          {(data.quotesMeta?.totalRows ?? 0) > 0 && (
            <LazyFinanceTable
              title="Quotes by BL (YTD growth)"
              totalRows={data.quotesMeta!.totalRows}
              filters={appliedFilters}
              table="quotes"
              fetchPage={fetchTablePage}
            />
          )}

          {(data.customersMeta?.totalRows ?? 0) > 0 && (
            <LazyFinanceTable
              title="Customer Summary"
              totalRows={data.customersMeta!.totalRows}
              filters={appliedFilters}
              table="customers"
              fetchPage={fetchTablePage}
            />
          )}
        </div>
      )}
    </>
  );
}
