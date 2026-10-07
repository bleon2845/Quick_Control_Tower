"use client";

import { useEffect, useMemo, useState } from "react";
import { formatUsd, FinanceMetricCardRow } from "@/components/finance/FinanceMetricCard";
import WarehouseBillingKpiCard from "@/components/finance/WarehouseBillingKpiCard";
import { ArrowDownToLine, ArrowUpFromLine, Warehouse } from "lucide-react";
import LazyFinanceTable from "@/components/finance/LazyFinanceTable";
import KpiSectionTitle from "@/components/kpi/KpiSectionTitle";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import {
  LEDGER_FINANCE_PALETTE,
  warehouseBillingMonthlyOption,
} from "@/components/finance/charts/options";
import { apiGetFinanceWarehouseBilling } from "@/lib/api";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceDashboard, FinanceFilterState, FinanceTableKey, FinanceTablePage } from "@/types/finance";

type WarehouseBillingSectionProps = {
  data: FinanceDashboard;
  filters: FinanceFilterState;
  chartsReady: boolean;
  updatedAt?: number;
  refreshing?: boolean;
  onRefresh: () => void;
  fetchPage: (
    filters: FinanceFilterState,
    table: FinanceTableKey,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<FinanceTablePage>;
};

function formatPallets(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

function lastSixTrend(trend: number[] | undefined, ytd: number[] | undefined): number[] {
  const source = trend?.length ? trend : (ytd ?? []);
  const slice = source.slice(-6);
  while (slice.length < 6) {
    slice.unshift(0);
  }
  return slice;
}

export default function WarehouseBillingSection({
  data,
  filters,
  chartsReady,
  updatedAt,
  refreshing = false,
  onRefresh,
  fetchPage,
}: WarehouseBillingSectionProps) {
  const { t } = useTranslation();
  const [warehouseClient, setWarehouseClient] = useState("All");
  const [billingOverride, setBillingOverride] = useState<
    NonNullable<FinanceDashboard["warehouseBilling"]> | null
  >(null);

  useEffect(() => {
    if (warehouseClient === "All") {
      setBillingOverride(null);
      return;
    }
    const controller = new AbortController();
    void apiGetFinanceWarehouseBilling(
      null,
      { ...filters, warehouseClient },
      controller.signal,
    )
      .then((payload) => setBillingOverride(payload))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
      });
    return () => controller.abort();
  }, [warehouseClient, filters.year, filters.month, filters.businessLine]);

  const billing = billingOverride ?? data.warehouseBilling;
  const tableFilters = useMemo(
    () => ({ ...filters, warehouseClient }),
    [filters, warehouseClient],
  );
  const monthlyOption = useMemo(
    () =>
      billing?.ytdMonthly.months.length
        ? warehouseBillingMonthlyOption(billing.ytdMonthly, LEDGER_FINANCE_PALETTE)
        : null,
    [billing?.ytdMonthly],
  );

  if (!billing?.visible) {
    return null;
  }

  const month = billing.month;
  const receivingBilled = month.receivingBilled ?? month.billed;
  const receivingPallets = month.receivingPallets ?? month.pallets;
  const storagePallets = month.storagePallets ?? 0;
  const storageBilled = month.storageBilled ?? 0;
  const locationLines = month.locationLines ?? 0;
  const outboundPallets = month.outboundPallets ?? 0;
  const outboundBilled = month.outboundBilled ?? 0;
  const orderLines = month.orderLines ?? 0;
  const asnRows =
    warehouseClient === "All"
      ? (data.warehouseAsnPalletsMeta?.totalRows ?? month.asnRows ?? month.asnLines ?? 0)
      : (month.asnRows ?? month.asnLines ?? 0);
  const storageRows =
    warehouseClient === "All"
      ? (data.warehouseStorageLocationsMeta?.totalRows ?? month.storageRows ?? locationLines)
      : (month.storageRows ?? locationLines);
  const outboundRows =
    warehouseClient === "All"
      ? (data.warehouseOutboundOrdersMeta?.totalRows ?? month.outboundRows ?? orderLines)
      : (month.outboundRows ?? orderLines);
  const hasSeries =
    billing.ytdMonthly.billed.some((v) => v > 0) ||
    billing.ytdMonthly.pallets.some((v) => v > 0) ||
    (billing.ytdMonthly.storageBilled ?? []).some((v) => v > 0) ||
    (billing.ytdMonthly.outboundBilled ?? []).some((v) => v > 0);
  const storageCaptured = month.storageCapturedAt;
  const clientOptions =
    data.warehouseBilling?.clients?.length ? data.warehouseBilling.clients : ["All"];

  return (
    <>
      <KpiSectionTitle
        title={t("finance.warehouseBilling")}
        updatedAt={updatedAt}
        onRefresh={onRefresh}
        refreshing={refreshing}
      />
      <div className="mb-3 max-w-xs">
        <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
          <Warehouse className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          {t("finance.warehouseClientFilter")}
        </label>
        <select
          value={warehouseClient}
          onChange={(e) => setWarehouseClient(e.target.value)}
          className="w-full rounded-[3px] border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm text-ledger-ink"
        >
          {clientOptions.map((client) => (
            <option key={client} value={client}>
              {client}
            </option>
          ))}
        </select>
      </div>
      <FinanceMetricCardRow prominent>
        <WarehouseBillingKpiCard
          title={t("finance.warehouseInbound")}
          value={formatUsd(receivingBilled)}
          subtitle={`${formatPallets(receivingPallets)} ${t("finance.warehouseUnits")}`}
          deltaPct={month.receivingChangePct ?? null}
          deltaHint={t("finance.warehouseVsPriorMonth")}
          icon={ArrowDownToLine}
          trend={lastSixTrend(month.receivingTrend, billing.ytdMonthly.receivingBilled)}
        />
        <WarehouseBillingKpiCard
          title={t("finance.warehouseStorage")}
          value={formatUsd(storageBilled)}
          subtitle={`${formatPallets(storagePallets)} ${t("finance.warehouseUnits")}`}
          deltaPct={month.storageChangePct ?? null}
          deltaHint={t("finance.warehouseVsPriorMonth")}
          icon={Warehouse}
          trend={lastSixTrend(month.storageTrend, billing.ytdMonthly.storageBilled)}
        />
        <WarehouseBillingKpiCard
          title={t("finance.warehouseOutbound")}
          value={formatUsd(outboundBilled)}
          subtitle={`${formatPallets(outboundPallets)} ${t("finance.warehouseUnits")}`}
          deltaPct={month.outboundChangePct ?? null}
          deltaHint={t("finance.warehouseVsPriorMonth")}
          icon={ArrowUpFromLine}
          trend={lastSixTrend(month.outboundTrend, billing.ytdMonthly.outboundBilled)}
        />
      </FinanceMetricCardRow>
      {(!billing.tariffLoaded) && (
        <p className="mb-3 text-xs text-amber-300">
          {t("finance.warehouseUploadHint")}
        </p>
      )}
      {locationLines === 0 && (
        <p className="mb-3 text-xs text-amber-300">
          {t("finance.warehouseStorageEmptyHint")}
        </p>
      )}
      {storageCaptured && (
        <p className="mb-3 text-xs text-quick-gray-light">
          {t("finance.warehouseStorageCaptured").replace("{when}", storageCaptured)}
        </p>
      )}
      <div className="mb-4">
        <ChartCard
          title={t("finance.warehouseBillingChart")}
          subtitle={`${billing.client} · ${t("finance.warehouseReceivingChartHint")}`}
          height={360}
          exportFilename="finance-warehouse-billing"
          empty={!chartsReady || !hasSeries}
          emptyMessage={t("finance.warehouseBillingEmpty")}
        >
          {chartsReady && monthlyOption && hasSeries && (
            <LazyEChart option={monthlyOption} height={360} skeletonVariant="combo" />
          )}
        </ChartCard>
      </div>
      {asnRows > 0 && (
        <LazyFinanceTable
          key={`asn-${warehouseClient}`}
          title={t("finance.warehouseAsnReport")}
          totalRows={asnRows}
          filters={tableFilters}
          table="warehouse_asn_pallets"
          downloadFilename="warehouse-receiving-pallets.csv"
          fetchPage={fetchPage}
        />
      )}
      {storageRows > 0 && (
        <LazyFinanceTable
          key={`storage-${warehouseClient}`}
          title={t("finance.warehouseStorageReport")}
          totalRows={storageRows}
          filters={tableFilters}
          table="warehouse_storage_locations"
          downloadFilename="warehouse-storage-locations.csv"
          fetchPage={fetchPage}
        />
      )}
      {outboundRows > 0 && (
        <LazyFinanceTable
          key={`outbound-${warehouseClient}`}
          title={t("finance.warehouseOutboundReport")}
          totalRows={outboundRows}
          filters={tableFilters}
          table="warehouse_outbound_orders"
          downloadFilename="warehouse-outbound-orders.csv"
          fetchPage={fetchPage}
        />
      )}
    </>
  );
}
