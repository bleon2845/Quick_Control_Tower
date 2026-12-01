"use client";

import { useRouter } from "next/navigation";
import { ClipboardList, Download, PackageOpen, RotateCcw, TriangleAlert } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ReceivingChrome } from "@/features/warehouse/components/ReceivingChrome";
import { priorityTone, statusTone } from "@/features/warehouse/components/receiving-tones";
import { useReceivingDashboard } from "@/features/warehouse/hooks/useReceiving";
import { formatCount, formatDockHour, formatOperationalDate, formatUnits } from "@/features/warehouse/model/format";
import type { DashboardTableRow, ReceivingDashboard, StatusSlice } from "@/features/warehouse/model/dashboard";
import { Button } from "@/shared/ui/button";
import { ChartCard } from "@/shared/ui/chart-card";
import { FixedTable, type FixedColumn } from "@/shared/ui/fixed-table";
import { KpiCard, KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { PanelCard } from "@/shared/ui/panel-card";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { StatusBadge } from "@/shared/ui/status-badge";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";

const RECEIPTS = "/platform/warehouse/receiving/receipts";
const TONE_CLASS: Record<StatusSlice["tone"], string> = {
  y: "bg-cabina-y",
  pos: "bg-cabina-pos",
  neg: "bg-cabina-neg",
  info: "bg-cabina-info",
  warn: "bg-cabina-warn",
  compare: "bg-cabina-chart-compare",
};

export function ReceivingDashboardPage() {
  const { t, locale } = useTranslation();
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const board = useReceivingDashboard();

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const data = board.data;
  return (
    <ReceivingChrome
      title={t("receiving.dashboard.title")}
      subtitle={t("receiving.dashboard.subtitle")}
      dataAsOfLabel={data ? t("receiving.dashboard.dataAsOf") : undefined}
      dataAsOf={data ? formatOperationalDate(data.measured_on, locale) : undefined}
      actions={
        <>
          <SegmentedControl
            label={t("receiving.dashboard.today")}
            value="today"
            disabledIds={["month", "year"]}
            options={[
              { id: "today", label: t("receiving.dashboard.today") },
              { id: "month", label: t("receiving.dashboard.month") },
              { id: "year", label: t("receiving.dashboard.year") },
            ]}
            onChange={() => undefined}
          />
          {data ? (
            <Button variant="secondary" icon={<Download className="h-3.5 w-3.5" aria-hidden />} onClick={() => exportWaiting(data.waiting)}>
              {t("receiving.dashboard.export")}
            </Button>
          ) : null}
        </>
      }
    >
      {board.isLoading && !data ? <DashboardSkeleton /> : null}
      {board.error && !data ? (
        <ErrorState
          title={t("receiving.dashboard.loadError")}
          detail={t("receiving.dashboard.emptyNext")}
          retryLabel={t("receiving.dashboard.retry")}
          onRetry={() => board.refetch()}
        />
      ) : null}
      {data ? <DashboardBody data={data} /> : null}
    </ReceivingChrome>
  );
}

function DashboardBody({ data }: { data: ReceivingDashboard }) {
  const { t, locale } = useTranslation();
  const columns = tableColumns(t, locale);
  const total = data.statuses.reduce((sum, item) => sum + item.asn_count, 0);
  const dockEmpty = data.hours.every((hour) => hour.expected === 0 && hour.booked === 0);

  return (
    <>
      <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard highlighted icon={PackageOpen} label={t("receiving.dashboard.openReceipts")} value={formatCount(data.open_receipts, locale)} footnote={`${formatCount(data.open_lines, locale)} ${t("receiving.dashboard.lines")}`} />
        <KpiCard icon={TriangleAlert} label={t("receiving.dashboard.urgent")} value={formatCount(data.urgent, locale)} footnote={t("receiving.dashboard.deliveryPassed")} />
        <KpiCard icon={RotateCcw} label={t("receiving.dashboard.openReturns")} value={formatCount(data.returns, locale)} footnote={`${formatCount(data.return_purchase_orders, locale)} ${t("receiving.dashboard.purchaseOrders")}`} />
        <KpiCard icon={ClipboardList} label={t("receiving.dashboard.expectedToday")} value={formatCount(data.expected_today, locale)} footnote={`${formatUnits(data.expected_units, locale)} ${t("receiving.dashboard.units")}`} />
      </div>
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_520px]">
        <div>
          <SectionTitle title={t("receiving.dashboard.receiptFlow")} count={formatCount(data.open_receipts, locale)} href={RECEIPTS} linkLabel={t("receiving.dashboard.openLink")} />
          <div className="grid gap-3">
            <PanelCard title={t("receiving.dashboard.statusDistribution")} aside={<span>{formatCount(total, locale)} {t("receiving.dashboard.orders")}</span>}>
              {total === 0 ? <EmptyState title={t("receiving.dashboard.emptyReceipts")} detail={t("receiving.dashboard.emptyNext")} /> : <StatusDistribution items={data.statuses} total={total} />}
            </PanelCard>
            <ChartCard
              title={t("receiving.dashboard.dockByHour")}
              categories={data.hours.map((hour) => formatDockHour(hour.hour, locale))}
              series={[
                { name: t("receiving.dashboard.expected"), kind: "bar", role: "primary", data: data.hours.map((hour) => hour.expected) },
                { name: t("receiving.dashboard.booked"), kind: "bar", role: "compare", data: data.hours.map((hour) => hour.booked) },
              ]}
              state={dockEmpty ? "empty" : "ready"}
              emptyTitle={t("receiving.dashboard.emptyChart")}
              emptyDetail={t("receiving.dashboard.emptyNext")}
            />
          </div>
        </div>
        <div>
          <SectionTitle
            title={t("receiving.dashboard.needsAction")}
            badge={data.urgent > 0 ? `${formatCount(data.urgent, locale)} ${t("receiving.dashboard.urgent")}` : undefined}
            href={RECEIPTS}
            linkLabel={t("receiving.dashboard.openLink")}
          />
          <PanelCard title={t("receiving.dashboard.waitingReceipts")} aside={<span>{t("receiving.dashboard.waiting")}</span>}>
            {data.waiting.length === 0 ? <EmptyState title={t("receiving.dashboard.emptyWaiting")} detail={t("receiving.dashboard.emptyNext")} /> : <FixedTable rows={data.waiting} columns={columns} rowKey={(row) => String(row.asn_id)} />}
          </PanelCard>
        </div>
      </div>
      <div className="mt-[26px] grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_520px]">
        <div>
          <SectionTitle title={t("receiving.dashboard.returns")} count={`${formatCount(data.returns, locale)} ASN`} href={RECEIPTS} linkLabel={t("receiving.dashboard.openLink")} />
          <PanelCard title={t("receiving.dashboard.asnAndReturns")}>
            {data.open_receipts === 0 ? (
              <EmptyState title={t("receiving.dashboard.emptyReceipts")} detail={t("receiving.dashboard.emptyNext")} />
            ) : (
              <KindDonut asn={data.asn_count} returns={data.returns} asnLabel={t("receiving.dashboard.asn")} returnsLabel={t("receiving.dashboard.returns")} />
            )}
          </PanelCard>
        </div>
        <div>
          <SectionTitle title={t("receiving.dashboard.toValidate")} href={RECEIPTS} linkLabel={t("receiving.dashboard.openLink")} />
          <PanelCard title={t("receiving.dashboard.awaitingPutaway")}>
            {data.putaway.length === 0 ? <EmptyState title={t("receiving.dashboard.emptyPutaway")} detail={t("receiving.dashboard.emptyNext")} /> : <FixedTable rows={data.putaway} columns={columns} rowKey={(row) => String(row.asn_id)} />}
          </PanelCard>
        </div>
      </div>
    </>
  );
}

function StatusDistribution({ items, total }: { items: StatusSlice[]; total: number }) {
  const { locale } = useTranslation();
  return (
    <div className="px-4 py-4">
      <div className="flex h-3.5 overflow-hidden rounded-full bg-cabina-s3" role="img" aria-label={items.map((item) => `${item.label} ${item.asn_count}`).join(", ")}>
        {items.map((item) => (
          <span key={item.status_key} className={TONE_CLASS[item.tone]} style={{ width: `${(item.asn_count / total) * 100}%` }} />
        ))}
      </div>
      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {items.map((item) => (
          <div key={item.status_key} className="rounded-lg border border-cabina-b1 px-3 py-2">
            <p className="flex items-center gap-1.5 text-[12px] text-cabina-t2">
              <span className={`h-1.5 w-1.5 rounded-full ${TONE_CLASS[item.tone]}`} aria-hidden />
              {item.label}
            </p>
            <p className="mt-1 text-[22px] font-semibold tabular-nums text-cabina-t1">{formatCount(item.asn_count, locale)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function KindDonut({ asn, returns, asnLabel, returnsLabel }: { asn: number; returns: number; asnLabel: string; returnsLabel: string }) {
  const { locale } = useTranslation();
  const total = Math.max(asn + returns, 1);
  const returnsShare = returns / total;
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className="flex flex-wrap items-center justify-center gap-8 px-4 py-6">
      <svg viewBox="0 0 120 120" className="h-36 w-36" role="img" aria-label={`${asnLabel} ${formatCount(asn, locale)}, ${returnsLabel} ${formatCount(returns, locale)}`}>
        <circle cx="60" cy="60" r={radius} fill="none" stroke="var(--chart-compare)" strokeWidth="16" />
        <circle
          cx="60"
          cy="60"
          r={radius}
          fill="none"
          stroke="var(--chart-primary)"
          strokeWidth="16"
          strokeDasharray={`${circumference * returnsShare} ${circumference}`}
          strokeLinecap="butt"
          transform="rotate(-90 60 60)"
        />
        <text x="60" y="64" textAnchor="middle" fill="var(--t1)" className="text-[24px] font-semibold">
          {formatCount(asn + returns, locale)}
        </text>
      </svg>
      <ul className="grid gap-2 text-[13px] text-cabina-t1">
        <li className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-[2px] bg-cabina-chart-compare" aria-hidden />
          {asnLabel} <span className="font-semibold tabular-nums">{formatCount(asn, locale)}</span>
        </li>
        <li className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-[2px] bg-cabina-chart-primary" aria-hidden />
          {returnsLabel} <span className="font-semibold tabular-nums">{formatCount(returns, locale)}</span>
        </li>
      </ul>
    </div>
  );
}

function tableColumns(t: (key: string) => string, locale: string): FixedColumn<DashboardTableRow>[] {
  return [
    { id: "asn", header: t("receiving.dashboard.asn"), mono: true, render: (row) => String(row.asn_id) },
    { id: "client", header: t("receiving.dashboard.client"), render: (row) => row.client_short_name ?? "" },
    { id: "priority", header: t("receiving.dashboard.priority"), render: (row) => <StatusBadge label={row.priority} tone={priorityTone(row.priority)} /> },
    { id: "status", header: t("receiving.dashboard.status"), render: (row) => <StatusBadge label={row.status_name} tone={statusTone(row.status_name)} /> },
    { id: "waiting", header: t("receiving.dashboard.waiting"), numeric: true, render: (row) => row.waiting_days == null ? "" : `${formatCount(row.waiting_days, locale)} ${t("receiving.dashboard.days")}` },
  ];
}

function DashboardSkeleton() {
  return (
    <div aria-hidden>
      <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCardSkeleton />
        <KpiCardSkeleton />
        <KpiCardSkeleton />
        <KpiCardSkeleton />
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_520px]">
        <BlockSkeleton />
        <BlockSkeleton />
      </div>
      <div className="mt-[26px] grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_520px]">
        <BlockSkeleton />
        <BlockSkeleton />
      </div>
    </div>
  );
}

function exportWaiting(rows: DashboardTableRow[]) {
  const header = "ASN,Client,Priority,Status,Waiting";
  const body = rows.map((row) => [row.asn_id, row.client_short_name ?? "", row.priority, row.status_name, row.waiting_days ?? ""].join(",")).join("\n");
  const blob = new Blob([`${header}\n${body}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "waiting-receipts.csv";
  link.click();
  URL.revokeObjectURL(url);
}
