"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  CircleCheck,
  Clock,
  Percent,
  Receipt,
  Sigma,
  Target,
  TrendingUp,
  User,
  UserPlus,
  Users,
} from "lucide-react";
import {
  apiGetFinanceTable,
} from "@/lib/api";
import { useFinanceProgressiveDashboard } from "@/hooks/useFinanceProgressiveDashboard";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import FinanceFiltersPanel from "@/components/finance/FinanceFiltersPanel";
import FinanceUpdateGuide from "@/components/finance/FinanceUpdateGuide";
import FinanceMetricCard, { avgGrowthLabel, formatUsd, FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import FinanceComplianceTable from "@/components/finance/FinanceComplianceTable";
import FinanceDataTable from "@/components/finance/FinanceDataTable";
import ComplianceGauges from "@/components/finance/ComplianceGauges";
import LazyFinanceTable from "@/components/finance/LazyFinanceTable";
import { blIcon } from "@/components/finance/financeIcons";
import KpiRefreshIndicator from "@/components/kpi/KpiRefreshIndicator";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import { SectionTitle } from "@/components/kpi/KpiCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import {
  bdmGroupedBarOption,
  customerBlHeatmapOption,
  LEDGER_FINANCE_PALETTE,
  ytdBlHeatmapOption,
  ytdMonthlyTotalOption,
  type YtdBlHeatmapView,
} from "@/components/finance/charts/options";
import { formatPct } from "@/lib/kpiFormat";
import { accentToStatus } from "@/lib/financeStatus";
import type { FinanceFilterState, FinanceTableKey } from "@/types/finance";

function rankingStatusLabel(
  accentColor: string | undefined,
  t: (key: string) => string,
): string | undefined {
  const status = accentToStatus(accentColor);
  if (status === "pos") return t("finance.statusHighest");
  if (status === "mid") return t("finance.statusMid");
  if (status === "neg") return t("finance.statusLowest");
  return undefined;
}

function isTotalCard(label: string): boolean {
  const key = label.trim().toUpperCase();
  return key === "TOTAL" || key.startsWith("TOTAL ");
}

function budgetComplianceLine(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "—";
  return `${pct.toFixed(1)}%`;
}

function budgetComplianceAccent(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "#FDD402";
  if (pct >= 100) return "#4ADE80";
  if (pct >= 80) return "#FDD402";
  return "#FF5C5C";
}

function HeatmapViewToggle({
  value,
  onChange,
}: {
  value: YtdBlHeatmapView;
  onChange: (view: YtdBlHeatmapView) => void;
}) {
  return (
    <div className="flex items-center gap-1.5">
      {(["summary", "clients"] as const).map((view) => (
        <button
          key={view}
          type="button"
          onClick={() => onChange(view)}
          className={`rounded-[6px] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide transition ${
            value === view
              ? "bg-ledger-ink text-[#F4F1E8]"
              : "border border-ledger-rule bg-ledger-surface text-ledger-ink-2 hover:border-ledger-ink hover:text-ledger-ink"
          }`}
        >
          {view === "summary" ? "Summary" : "Clients"}
        </button>
      ))}
    </div>
  );
}

export default function FinancesDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();
  const [invoicedHeatmapView, setInvoicedHeatmapView] =
    useState<YtdBlHeatmapView>("summary");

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
    (
      f: FinanceFilterState,
      table: FinanceTableKey,
      page: number,
      pageSize: number,
      signal: AbortSignal,
    ) => {
      if (!isAuthenticated) return Promise.reject(new Error("Not authenticated"));
      return apiGetFinanceTable(null, f, table, page, pageSize, signal);
    },
    [isAuthenticated],
  );

  const monthlyOption = useMemo(
    () =>
      data?.ytdMonthlyTotal?.months.length
        ? ytdMonthlyTotalOption(data.ytdMonthlyTotal, LEDGER_FINANCE_PALETTE)
        : null,
    [data?.ytdMonthlyTotal],
  );
  const heatmapOption = useMemo(
    () =>
      data?.ytdBlHeatmap?.blLabels.length
        ? ytdBlHeatmapOption(data.ytdBlHeatmap, LEDGER_FINANCE_PALETTE, invoicedHeatmapView)
        : null,
    [data?.ytdBlHeatmap, invoicedHeatmapView],
  );
  const customerHeatmapOption = useMemo(
    () =>
      data?.customerBlHeatmap?.blLabels.length
        ? customerBlHeatmapOption(data.customerBlHeatmap, LEDGER_FINANCE_PALETTE)
        : null,
    [data?.customerBlHeatmap],
  );
  const commercialOption = useMemo(
    () =>
      data?.commercialYtdGrouped?.series.length
        ? bdmGroupedBarOption(
            data.commercialYtdGrouped,
            "Commercial sales ($K)",
            false,
            LEDGER_FINANCE_PALETTE,
          )
        : null,
    [data?.commercialYtdGrouped],
  );
  const newCustomerOption = useMemo(
    () =>
      data?.newCustomerYtdGrouped?.series.length
        ? bdmGroupedBarOption(
            data.newCustomerYtdGrouped,
            "New sales ($K)",
            true,
            LEDGER_FINANCE_PALETTE,
          )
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
      <FinanceUpdateGuide />

      {(refreshing || (loading && data)) && (
        <KpiRefreshIndicator phase={phase} label="Recalculating finance analytics…" />
      )}

      {loading && !data && (
        <div className="flex h-48 items-center justify-center">
          <div
            className="h-8 w-8 animate-spin rounded-full border-2 border-t-transparent"
            style={{
              borderColor: "var(--finance-spinner-border, #FDD402)",
              borderTopColor: "transparent",
            }}
          />
        </div>
      )}

      {error && (
        <div className="finance-error glass-card mb-4 border-red-400/30 p-4 text-red-300">{error}</div>
      )}

      {data?.empty && !data.ytdBlCards?.length && (
        <div className="finance-empty glass-card p-6 text-quick-gray-light">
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
              <KpiSectionTitle
                title={t("finance.budgetCompliance")}
                updatedAt={zoneTimestamps.summary}
                onRefresh={() => refreshZone("summary")}
                refreshing={zoneRefreshing === "summary"}
              />
              <FinanceMetricCardRow prominent>
                <FinanceMetricCard
                  title="Total Budget"
                  value={formatUsd(data.compliance.totalBudget)}
                  prominent
                  accentColor="#FDD402"
                  icon={Target}
                />
                <FinanceMetricCard
                  title="Total Invoiced"
                  value={formatUsd(data.compliance.totalInvoiced)}
                  prominent
                  accentColor="#A5A5A5"
                  icon={Receipt}
                />
                <FinanceMetricCard
                  title="In Progress"
                  value={formatUsd(data.compliance.totalInProgress)}
                  prominent
                  accentColor="#A5A5A5"
                  icon={Clock}
                />
                <FinanceMetricCard
                  title="Total Executed"
                  value={formatUsd(data.compliance.totalExecuted)}
                  prominent
                  accentColor="#A5A5A5"
                  icon={CircleCheck}
                />
                <FinanceMetricCard
                  title="Closing Forecast"
                  value={formatUsd(data.compliance.closingForecast)}
                  prominent
                  accentColor="#A5A5A5"
                  icon={TrendingUp}
                />
                <FinanceMetricCard
                  title="% Compl. Forecast"
                  value={formatPct(data.compliance.complianceForecastPct)}
                  prominent
                  accentColor="#FDD402"
                  icon={Percent}
                />
              </FinanceMetricCardRow>
              {data.complianceBlTable && data.complianceBlTable.rows.length > 0 && (
                <FinanceComplianceTable
                  columns={data.complianceBlTable.columns}
                  rows={data.complianceBlTable.rows}
                />
              )}
              {(data.pendingReviewMeta?.totalRows ?? 0) > 0 ||
              (data.missingBdmMeta?.totalRows ?? 0) > 0 ||
              (data.negativeIncomeMeta?.totalRows ?? 0) > 0 ? (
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
                  {(data.negativeIncomeMeta?.totalRows ?? 0) > 0 && (
                    <LazyFinanceTable
                      title={t("finance.negativeIncomeTitle")}
                      totalRows={data.negativeIncomeMeta!.totalRows}
                      filters={appliedFilters}
                      table="negative_income"
                      fetchPage={fetchTablePage}
                    />
                  )}
                </div>
              ) : null}
            </>
          )}

          <>
            <KpiSectionTitle
              title={t("finance.ytdAccumulated")}
              updatedAt={zoneTimestamps.charts}
              onRefresh={() => refreshZone("charts")}
              refreshing={zoneRefreshing === "charts"}
            />
            {(data.ytdBlCards?.length ?? 0) > 0 && (
              <FinanceMetricCardRow>
                {data.ytdBlCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.bl}
                    compact
                    title={card.bl}
                    value={formatUsd(card.amount)}
                    accentColor={card.accentColor}
                    icon={blIcon(card.bl)}
                    statusLabel={t("finance.complAccBud")}
                    lines={[budgetComplianceLine(card.budgetCompliancePct)]}
                  />
                ))}
                {data.ytdTotal && (
                  <FinanceMetricCard
                    compact
                    title="TOTAL"
                    value={formatUsd(data.ytdTotal.amount)}
                    accentColor={budgetComplianceAccent(data.ytdTotal.budgetCompliancePct)}
                    icon={Sigma}
                    statusLabel={t("finance.complAccBud")}
                    lines={[budgetComplianceLine(data.ytdTotal.budgetCompliancePct)]}
                  />
                )}
              </FinanceMetricCardRow>
            )}
            <div className="mb-6 grid gap-4">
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
                    subtitle={
                      invoicedHeatmapView === "summary"
                        ? "Heatmap by BL and month — amount (budget compliance %); current month uses closing forecast"
                        : "Heatmap by BL and month — customer count and average revenue per customer"
                    }
                    height={360}
                    exportFilename={
                      invoicedHeatmapView === "summary"
                        ? "finance-ytd-heatmap"
                        : "finance-ytd-heatmap-clients"
                    }
                    empty={!heatmapOption}
                    emptyMessage="No BL heatmap data."
                    headerExtra={
                      <HeatmapViewToggle
                        value={invoicedHeatmapView}
                        onChange={setInvoicedHeatmapView}
                      />
                    }
                  >
                    {heatmapOption && (
                      <LazyEChart option={heatmapOption} height={360} skeletonVariant="bar" />
                    )}
                  </ChartCard>
                  {data.ytdExecutedTable && data.ytdExecutedTable.rows.length > 0 && (
                    <FinanceDataTable
                      title="YTD invoiced by business line"
                      columns={data.ytdExecutedTable.columns}
                      rows={data.ytdExecutedTable.rows}
                      totalRows={data.ytdExecutedTable.rows.length}
                      downloadFilename="finance-ytd-executed.csv"
                      normalizeFinance
                    />
                  )}
                </>
              ) : (
                <div className="flex h-48 items-center justify-center rounded-[3px] border border-white/10">
                  <div
                    className="h-8 w-8 animate-spin rounded-full border-2 border-t-transparent"
                    style={{
                      borderColor: "var(--finance-spinner-border, #FDD402)",
                      borderTopColor: "transparent",
                    }}
                  />
                </div>
              )}
            </div>
          </>

          {(data.commercialBdmCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.commercialYtd")}</SectionTitle>
              <FinanceMetricCardRow splitDetails>
                {data.commercialBdmCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    splitDetails
                    title={card.label}
                    value={formatUsd(card.amount)}
                    accentColor={card.accentColor}
                    icon={User}
                    statusLabel={rankingStatusLabel(card.accentColor, t)}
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
                  fixed
                />
              )}
            </>
          )}

          {(data.newCustomerBdmCards?.length ?? 0) > 0 && (
            <>
              <SectionTitle>{t("finance.newCustomers")}</SectionTitle>
              <FinanceMetricCardRow splitDetails>
                {data.newCustomerBdmCards!.map((card) => (
                  <FinanceMetricCard
                    key={card.label}
                    splitDetails
                    title={card.label}
                    value={formatUsd(card.amount)}
                    accentColor={card.accentColor}
                    icon={UserPlus}
                    statusLabel={rankingStatusLabel(card.accentColor, t)}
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
                      fixed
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
                    icon={isTotalCard(card.label) ? Users : blIcon(card.label)}
                    statusLabel={
                      isTotalCard(card.label)
                        ? undefined
                        : rankingStatusLabel(card.accentColor, t)
                    }
                  />
                ))}
              </FinanceMetricCardRow>
              {chartsReady ? (
                <ChartCard
                  title="Customers by Business Line"
                  subtitle="Customers invoiced each month by number of business lines (MoM growth %)"
                  height={380}
                  className="mb-6"
                  exportFilename="finance-customer-heatmap"
                  empty={!customerHeatmapOption}
                  emptyMessage="No customer heatmap data."
                >
                  {customerHeatmapOption && (
                    <LazyEChart option={customerHeatmapOption} height={380} skeletonVariant="bar" />
                  )}
                </ChartCard>
              ) : (
                <div className="mb-6 flex h-48 items-center justify-center rounded-[3px] border border-white/10">
                  <div
                    className="h-8 w-8 animate-spin rounded-full border-2 border-t-transparent"
                    style={{
                      borderColor: "var(--finance-spinner-border, #FDD402)",
                      borderTopColor: "transparent",
                    }}
                  />
                </div>
              )}
              {(data.momCustomersMeta?.totalRows ?? 0) > 0 ||
              (data.inactiveCustomersMeta?.totalRows ?? 0) > 0 ? (
                <div className="mt-2 flex flex-col gap-3">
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
