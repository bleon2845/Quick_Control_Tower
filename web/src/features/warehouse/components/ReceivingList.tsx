"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ReceivingChrome } from "@/features/warehouse/components/ReceivingChrome";
import { lineKey, ReceivingLinesTable } from "@/features/warehouse/components/receiving-columns";
import { priorityTone, statusTone } from "@/features/warehouse/components/receiving-tones";
import { useReceiving } from "@/features/warehouse/hooks/useReceiving";
import { formatDay, formatOperationalDate, formatUnits } from "@/features/warehouse/model/format";
import type { ReceivingRow } from "@/features/warehouse/model/receiving";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { StatusBadge } from "@/shared/ui/status-badge";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";

export function ReceivingListPage() {
  const { t, locale } = useTranslation();
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const board = useReceiving();
  const [activeId, setActiveId] = useState<string | null>(null);

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const data = board.data;
  const active = data?.rows.find((row) => lineKey(row) === activeId) ?? null;

  return (
    <ReceivingChrome
      title={t("receiving.title")}
      subtitle={t("receiving.subtitle")}
      dataAsOfLabel={data ? t("receiving.dashboard.dataAsOf") : undefined}
      dataAsOf={data ? formatOperationalDate(data.measured_on, locale) : undefined}
    >
      {board.isLoading && !data ? <BlockSkeleton /> : null}
      {board.error && !data ? (
        <ErrorState
          title={t("receiving.dashboard.loadError")}
          detail={t("receiving.dashboard.emptyNext")}
          retryLabel={t("receiving.dashboard.retry")}
          onRetry={() => board.refetch()}
        />
      ) : null}
      {data ? (
        <ReceivingLinesTable
          rows={data.rows}
          activeKey={activeId}
          onActivate={(row) => setActiveId(lineKey(row))}
        />
      ) : null}
      <DetailPanel open={active != null} title={active ? `ASN ${active.asn_id}` : ""} closeLabel={t("receiving.detail.close")} onClose={() => setActiveId(null)}>
        {active ? <LineDetail row={active} /> : null}
      </DetailPanel>
    </ReceivingChrome>
  );
}

function LineDetail({ row }: { row: ReceivingRow }) {
  const { t, locale } = useTranslation();
  const yes = t("receiving.detail.yes");
  const no = t("receiving.detail.no");
  const fields: { label: string; value: string; mono?: boolean; numeric?: boolean; badge?: "status" | "priority" }[] = [
    { label: t("receiving.columns.client"), value: text(row.client_short_name) },
    { label: t("receiving.columns.asn"), value: String(row.asn_id), mono: true },
    { label: t("receiving.columns.item"), value: String(row.asn_item_id), numeric: true },
    { label: t("receiving.columns.po"), value: text(row.po_reference), mono: true },
    { label: t("receiving.columns.supplier"), value: text(row.supplier) },
    { label: t("receiving.columns.productSupplier"), value: text(row.product_supplier) },
    { label: t("receiving.columns.estimatedDelivery"), value: formatDay(row.estimated_delivery, locale) },
    { label: t("receiving.columns.goodsInType"), value: text(row.goods_in_type) },
    { label: t("receiving.columns.quantity"), value: text(row.quantity), numeric: true },
    { label: t("receiving.columns.status"), value: row.status_name, badge: "status" },
    { label: t("receiving.columns.statusUpdated"), value: formatDay(row.status_updated_at, locale) },
    { label: t("receiving.columns.statusUpdatedBy"), value: text(row.status_updated_by) },
    { label: t("receiving.columns.warehouse"), value: text(row.warehouse_id) },
    { label: t("receiving.columns.sku"), value: text(row.sku), mono: true },
    { label: t("receiving.columns.product"), value: text(row.product_name) },
    { label: t("receiving.columns.ean"), value: text(row.ean) },
    { label: t("receiving.columns.upc"), value: text(row.upc) },
    { label: t("receiving.columns.expected"), value: formatUnits(row.quantity_expected ?? "", locale), numeric: true },
    { label: t("receiving.columns.received"), value: formatUnits(row.quantity_received ?? "", locale), numeric: true },
    { label: t("receiving.columns.booked"), value: formatUnits(row.quantity_booked ?? "", locale), numeric: true },
    { label: t("receiving.columns.onOrder"), value: text(row.on_order), numeric: true },
    { label: t("receiving.columns.sscc"), value: text(row.sscc_number), mono: true },
    { label: t("receiving.columns.tiempo"), value: text(row.tiempo_asn_dias), numeric: true },
    { label: t("receiving.columns.priority"), value: row.priority, badge: "priority" },
    { label: t("receiving.columns.dias"), value: text(row.dias), numeric: true },
    { label: t("receiving.columns.diasTipo"), value: text(row.dias_tipo) },
    { label: t("receiving.detail.goodsKind"), value: row.goods_kind === "return" ? t("receiving.receipts.returns") : t("receiving.dashboard.asn") },
    { label: t("receiving.receipts.expectedToday"), value: row.expected_today ? yes : no },
  ];

  return (
    <dl className="grid gap-3">
      {fields.map((field) => (
        <div key={field.label} className="border-b border-cabina-b1 pb-3">
          <dt className="text-[12px] text-cabina-t2">{field.label}</dt>
          <dd className={`mt-1 text-[13px] text-cabina-t1 ${field.mono ? "font-mono" : ""} ${field.numeric ? "font-semibold tabular-nums" : ""}`}>
            {field.badge === "status" ? <StatusBadge label={field.value} tone={statusTone(field.value)} /> : null}
            {field.badge === "priority" ? <StatusBadge label={field.value} tone={priorityTone(field.value)} /> : null}
            {field.badge ? null : field.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function text(value: string | number | null): string {
  if (value == null) return "";
  return String(value);
}
