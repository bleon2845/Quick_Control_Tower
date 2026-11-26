"use client";

import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useReceiving } from "@/features/warehouse/hooks/useReceiving";
import { formatDay, formatUnits } from "@/features/warehouse/model/format";
import type { ReceivingRow } from "@/features/warehouse/model/receiving";
import { ReceivingFrame } from "@/features/warehouse/components/ReceivingFrame";
import { DynamicTable, type DynamicColumn, type DynamicView } from "@/shared/ui/dynamic-table";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";

export function ReceivingReceiptsPage() {
  const { t, locale } = useTranslation();
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const board = useReceiving();

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const columns = receiptColumns(t, locale);
  const views: DynamicView<ReceivingRow>[] = [
    { id: "all", label: t("receiving.receipts.all"), match: () => true },
    { id: "urgent", label: t("receiving.receipts.urgent"), match: (row) => row.priority === "Urgent" },
    { id: "returns", label: t("receiving.receipts.returns"), match: (row) => row.goods_kind === "return" },
    { id: "expected", label: t("receiving.receipts.expectedToday"), match: (row) => row.expected_today },
  ];

  return (
    <ReceivingFrame title={t("receiving.receipts.title")} subtitle={t("receiving.receipts.subtitle")}>
      {board.isLoading ? <BlockSkeleton /> : null}
      {board.error ? (
        <ErrorState
          title={t("receiving.dashboard.loadError")}
          detail={t("receiving.dashboard.emptyNext")}
          retryLabel={t("receiving.dashboard.retry")}
          onRetry={() => board.refetch()}
        />
      ) : null}
      {board.data ? (
        <DynamicTable
          rows={board.data.rows}
          columns={columns}
          views={views}
          rowKey={(row) => `${row.client_id}-${row.asn_id}-${row.asn_item_id}`}
          searchLabel={t("receiving.receipts.search")}
          searchText={(row) => [row.asn_id, row.po_reference, row.sku, row.supplier, row.client_short_name].filter(Boolean).join(" ")}
          exportLabel={t("receiving.receipts.export")}
          exportSelectedLabel={t("receiving.receipts.exportSelected")}
          columnsLabel={t("receiving.receipts.columns")}
          comfortableLabel={t("receiving.receipts.comfortable")}
          compactLabel={t("receiving.receipts.compact")}
          selectedLabel={t("receiving.receipts.selected")}
          showingLabel={(from, to, total) => `${t("receiving.receipts.showing")} ${from}–${to} ${t("receiving.receipts.of")} ${total.toLocaleString(locale === "es" ? "es-ES" : "en-US")}`}
          emptyTitle={t("receiving.receipts.empty")}
          emptyDetail={t("receiving.receipts.emptyNext")}
        />
      ) : null}
    </ReceivingFrame>
  );
}

function receiptColumns(t: (key: string) => string, locale: string): DynamicColumn<ReceivingRow>[] {
  const text = (header: string, id: keyof ReceivingRow, extra?: Partial<DynamicColumn<ReceivingRow>>): DynamicColumn<ReceivingRow> => ({
    id,
    header,
    render: (row) => display(row[id]),
    sortValue: (row) => display(row[id]),
    ...extra,
  });
  return [
    text(t("receiving.columns.client"), "client_short_name"),
    { id: "asn_id", header: t("receiving.columns.asn"), mono: true, render: (row) => String(row.asn_id), sortValue: (row) => row.asn_id },
    { id: "asn_item_id", header: t("receiving.columns.item"), numeric: true, render: (row) => String(row.asn_item_id), sortValue: (row) => row.asn_item_id },
    text(t("receiving.columns.po"), "po_reference", { mono: true }),
    text(t("receiving.columns.supplier"), "supplier"),
    text(t("receiving.columns.productSupplier"), "product_supplier", { defaultVisible: false }),
    { id: "estimated_delivery", header: t("receiving.columns.estimatedDelivery"), render: (row) => formatDay(row.estimated_delivery, locale), sortValue: (row) => row.estimated_delivery ?? "" },
    text(t("receiving.columns.goodsInType"), "goods_in_type"),
    text(t("receiving.columns.quantity"), "quantity", { numeric: true }),
    text(t("receiving.columns.status"), "status_name"),
    { id: "status_updated_at", header: t("receiving.columns.statusUpdated"), render: (row) => formatDay(row.status_updated_at, locale), sortValue: (row) => row.status_updated_at ?? "" },
    text(t("receiving.columns.statusUpdatedBy"), "status_updated_by", { defaultVisible: false }),
    text(t("receiving.columns.warehouse"), "warehouse_id", { defaultVisible: false }),
    text(t("receiving.columns.sku"), "sku", { mono: true }),
    text(t("receiving.columns.product"), "product_name"),
    text(t("receiving.columns.ean"), "ean", { defaultVisible: false }),
    text(t("receiving.columns.upc"), "upc", { defaultVisible: false }),
    { id: "quantity_expected", header: t("receiving.columns.expected"), numeric: true, render: (row) => formatUnits(row.quantity_expected ?? "", locale), sortValue: (row) => Number(row.quantity_expected ?? 0) },
    { id: "quantity_received", header: t("receiving.columns.received"), numeric: true, render: (row) => formatUnits(row.quantity_received ?? "", locale), sortValue: (row) => Number(row.quantity_received ?? 0) },
    { id: "quantity_booked", header: t("receiving.columns.booked"), numeric: true, defaultVisible: false, render: (row) => formatUnits(row.quantity_booked ?? "", locale), sortValue: (row) => Number(row.quantity_booked ?? 0) },
    text(t("receiving.columns.onOrder"), "on_order", { numeric: true, defaultVisible: false }),
    text(t("receiving.columns.sscc"), "sscc_number", { defaultVisible: false }),
    text(t("receiving.columns.tiempo"), "tiempo_asn_dias", { numeric: true }),
    text(t("receiving.columns.priority"), "priority"),
    text(t("receiving.columns.dias"), "dias", { numeric: true }),
    text(t("receiving.columns.diasTipo"), "dias_tipo"),
  ];
}

function display(value: ReceivingRow[keyof ReceivingRow]): string {
  if (value == null) return "";
  return String(value);
}
