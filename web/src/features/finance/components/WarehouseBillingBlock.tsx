"use client";

import { useMemo } from "react";
import { ArrowDownToLine, ArrowUpFromLine, Warehouse, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { SectionTitle } from "@/shared/ui/section-title";
import type { FinanceDashboard, FinanceFilterState, FinanceTableKey, FinanceTablePage } from "@/types/finance";
import { cabinaWarehouseBillingOption } from "@/features/finance/charts/cabina-options";
import { ChartPanel } from "@/features/finance/components/ChartPanel";
import { LazyFinanceTable } from "@/features/finance/components/LazyFinanceTable";
import { formatUsd } from "@/features/finance/model/format";

type WarehouseBillingBlockProps = {
  data: Pick<
    FinanceDashboard,
    "warehouseBilling" | "warehouseAsnPalletsMeta" | "warehouseStorageLocationsMeta" | "warehouseOutboundOrdersMeta"
  >;
  filters: FinanceFilterState;
  chartsReady: boolean;
  fetchPage: (
    filters: FinanceFilterState,
    table: FinanceTableKey,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<FinanceTablePage>;
};

function formatPallets(value: number): string {
  return value.toLocaleString(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

function lastSixTrend(trend: number[] | undefined, ytd: number[] | undefined): number[] {
  const source = trend?.length ? trend : (ytd ?? []);
  const slice = source.slice(-6);
  while (slice.length < 6) slice.unshift(0);
  return slice;
}

export function WarehouseBillingBlock({ data, filters, chartsReady, fetchPage }: WarehouseBillingBlockProps) {
  const { t } = useTranslation();
  const warehouseClient = filters.warehouseClient ?? "All";
  const billing = data.warehouseBilling;
  const tableFilters = useMemo(() => ({ ...filters, warehouseClient }), [filters, warehouseClient]);
  const monthlyOption = useMemo(
    () => (billing?.ytdMonthly.months.length ? cabinaWarehouseBillingOption(billing.ytdMonthly) : null),
    [billing?.ytdMonthly],
  );

  if (!billing?.visible) return null;

  const month = billing.month;
  const receivingBilled = month.receivingBilled ?? month.billed;
  const receivingPallets = month.receivingPallets ?? month.pallets;
  const storagePallets = month.storagePallets ?? 0;
  const storageBilled = month.storageBilled ?? 0;
  const locationLines = month.locationLines ?? 0;
  const outboundPallets = month.outboundPallets ?? 0;
  const outboundBilled = month.outboundBilled ?? 0;
  const orderLines = month.orderLines ?? 0;
  const asnRows = warehouseClient === "All" ? (data.warehouseAsnPalletsMeta?.totalRows ?? month.asnRows ?? month.asnLines ?? 0) : (month.asnRows ?? month.asnLines ?? 0);
  const storageRows = warehouseClient === "All" ? (data.warehouseStorageLocationsMeta?.totalRows ?? month.storageRows ?? locationLines) : (month.storageRows ?? locationLines);
  const outboundRows = warehouseClient === "All" ? (data.warehouseOutboundOrdersMeta?.totalRows ?? month.outboundRows ?? orderLines) : (month.outboundRows ?? orderLines);
  const hasSeries =
    billing.ytdMonthly.billed.some((value) => value > 0) ||
    billing.ytdMonthly.pallets.some((value) => value > 0) ||
    (billing.ytdMonthly.storageBilled ?? []).some((value) => value > 0) ||
    (billing.ytdMonthly.outboundBilled ?? []).some((value) => value > 0);
  const skuAlerts = billing.skuLocationAlerts ?? [];

  return (
    <section className="mt-6">
      <SectionTitle title={t("finance.warehouseBilling")} />
      {skuAlerts.length > 0 ? (
        <div role="alert" className="mb-3 rounded-xl border border-cabina-b1 bg-cabina-y-soft px-4 py-3 text-[13px] text-cabina-y-ink">
          <p className="font-semibold">{t("finance.warehouseBenecasaSkuAlert")}</p>
          <ul className="mt-2 space-y-1">
            {skuAlerts.map((alert) => (
              <li key={`${alert.warehouse}-${alert.location}`}>
                {t("finance.warehouseBenecasaSkuAlertItem")
                  .replace("{warehouse}", alert.warehouse || "—")
                  .replace("{location}", alert.location)
                  .replace("{type}", alert.type || "—")
                  .replace("{count}", String(alert.skuCount))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="mb-3 overflow-x-auto">
        <div className="grid w-full gap-2" style={{ gridTemplateColumns: "repeat(3, minmax(14rem, 1fr))" }}>
          <BillingKpi
            title={t("finance.warehouseInbound")}
            value={formatUsd(receivingBilled)}
            subtitle={`${formatPallets(receivingPallets)} ${t("finance.warehouseUnits")}`}
            deltaPct={month.receivingChangePct ?? null}
            deltaHint={t("finance.warehouseVsPriorMonth")}
            icon={ArrowDownToLine}
            trend={lastSixTrend(month.receivingTrend, billing.ytdMonthly.receivingBilled)}
          />
          <BillingKpi
            title={t("finance.warehouseStorage")}
            value={formatUsd(storageBilled)}
            subtitle={`${formatPallets(storagePallets)} ${t("finance.warehouseUnits")}`}
            deltaPct={month.storageChangePct ?? null}
            deltaHint={t("finance.warehouseVsPriorMonth")}
            icon={Warehouse}
            trend={lastSixTrend(month.storageTrend, billing.ytdMonthly.storageBilled)}
          />
          <BillingKpi
            title={t("finance.warehouseOutbound")}
            value={formatUsd(outboundBilled)}
            subtitle={`${formatPallets(outboundPallets)} ${t("finance.warehouseUnits")}`}
            deltaPct={month.outboundChangePct ?? null}
            deltaHint={t("finance.warehouseVsPriorMonth")}
            icon={ArrowUpFromLine}
            trend={lastSixTrend(month.outboundTrend, billing.ytdMonthly.outboundBilled)}
          />
        </div>
      </div>
      {!billing.tariffLoaded ? <p className="mb-3 text-[12.5px] text-cabina-y-ink">{t("finance.warehouseUploadHint")}</p> : null}
      {locationLines === 0 ? <p className="mb-3 text-[12.5px] text-cabina-y-ink">{t("finance.warehouseStorageEmptyHint")}</p> : null}
      {month.storageCapturedAt ? (
        <p className="mb-3 text-[12.5px] text-cabina-t2">{t("finance.warehouseStorageCaptured").replace("{when}", month.storageCapturedAt)}</p>
      ) : null}
      <ChartPanel
        title={t("finance.warehouseBillingChart")}
        legend={[
          { label: "Receiving", color: "#D9A800" },
          { label: "Storage", color: "#8D887D" },
          { label: "Outbound", color: "#1C1B19" },
          { label: "Pallets", color: "#1F6F4A" },
        ]}
        option={monthlyOption}
        state={!chartsReady ? "loading" : monthlyOption && hasSeries ? "ready" : "empty"}
        emptyTitle={t("finance.warehouseBillingEmpty")}
        emptyDetail={t("finance.board.noMonthlyDetail")}
        description={t("finance.warehouseBillingChart")}
      />
      <div className="mt-3 flex flex-col gap-3">
        {asnRows > 0 ? (
          <LazyFinanceTable
            key={`asn-${warehouseClient}`}
            title={t("finance.warehouseAsnReport")}
            totalRows={asnRows}
            filters={tableFilters}
            table="warehouse_asn_pallets"
            downloadFilename="warehouse-receiving-pallets.csv"
            fetchPage={fetchPage}
          />
        ) : null}
        {storageRows > 0 ? (
          <LazyFinanceTable
            key={`storage-${warehouseClient}`}
            title={t("finance.warehouseStorageReport")}
            totalRows={storageRows}
            filters={tableFilters}
            table="warehouse_storage_locations"
            downloadFilename="warehouse-storage-locations.csv"
            fetchPage={fetchPage}
          />
        ) : null}
        {outboundRows > 0 ? (
          <LazyFinanceTable
            key={`outbound-${warehouseClient}`}
            title={t("finance.warehouseOutboundReport")}
            totalRows={outboundRows}
            filters={tableFilters}
            table="warehouse_outbound_orders"
            downloadFilename="warehouse-outbound-orders.csv"
            fetchPage={fetchPage}
          />
        ) : null}
      </div>
    </section>
  );
}

function BillingKpi({
  title,
  value,
  subtitle,
  deltaPct,
  deltaHint,
  icon: Icon,
  trend,
}: {
  title: string;
  value: string;
  subtitle: string;
  deltaPct: number | null;
  deltaHint: string;
  icon: LucideIcon;
  trend: number[];
}) {
  const tone = deltaPct == null ? "n" : deltaPct >= 0 ? "pos" : "neg";
  const edge = tone === "pos" ? "border-l-cabina-pos" : tone === "neg" ? "border-l-cabina-neg" : "border-l-cabina-t3";
  const deltaClass = tone === "pos" ? "text-cabina-pos" : tone === "neg" ? "text-cabina-neg" : "text-cabina-t3";
  return (
    <article className={`flex h-full min-w-0 flex-col rounded-xl border border-cabina-b1 border-l-4 bg-cabina-s1 p-4 shadow-card ${edge}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-[12.5px] font-medium text-cabina-t2">{title}</p>
          <p className="mt-2 text-[22px] font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums">{value}</p>
          <p className="mt-2 text-[12px] text-cabina-t2">{subtitle}</p>
          <p className={`mt-1 text-[12px] font-semibold ${deltaClass}`}>
            {deltaPct == null ? "—" : `${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%`}
            <span className="ml-1 font-normal text-cabina-t2">{deltaHint}</span>
          </p>
        </div>
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-cabina-s3 text-cabina-t1">
          <Icon className="h-[15px] w-[15px]" strokeWidth={1.9} aria-hidden />
        </span>
      </div>
      <Sparkline values={trend} tone={tone === "n" ? "neutral" : tone} />
    </article>
  );
}

function Sparkline({ values, tone }: { values: number[]; tone: "pos" | "neg" | "neutral" }) {
  const color = tone === "pos" ? "#1F6F4A" : tone === "neg" ? "#A8332B" : "#A9A498";
  const width = 168;
  const height = 48;
  const series = values.length ? values : [0, 0];
  const min = Math.min(...series);
  const max = Math.max(...series);
  const span = max - min || 1;
  const last = Math.max(series.length - 1, 1);
  const points = series.map((value, index) => {
    const x = 4 + (index / last) * (width - 8);
    const y = height - 6 - ((value - min) / span) * (height - 12);
    return `${x},${y}`;
  });
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="mt-2 h-12 w-full" aria-hidden>
      <polyline points={points.join(" ")} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}
