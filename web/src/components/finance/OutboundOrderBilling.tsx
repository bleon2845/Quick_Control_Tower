"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetOutboundOrders } from "@/lib/api";
import type { OutboundOrderRow } from "@/types/finance";

function formatDay(value: string | null, locale: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(locale === "es" ? "es-CO" : "en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(date);
}

function formatQty(value: number | null, locale: string): string {
  if (value == null) return "—";
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US", {
    maximumFractionDigits: 0,
  }).format(value);
}

function cell(value: string | null): string {
  return value?.trim() ? value : "—";
}

function statusClass(status: string | null): string {
  return status === "Invoiced" ? "fin-pos" : "fin-neg";
}

function outboundExportRows(
  rows: OutboundOrderRow[],
  locale: string,
  t: (key: string) => string,
): Record<string, unknown>[] {
  const header = (key: string) => t(`finance.outboundOrders.columns.${key}`).toUpperCase();
  return rows.map((row) => ({
    [header("client")]: row.client ?? "",
    [header("orderId")]: row.orderId,
    [header("orderNumber")]: row.orderNumber ?? "",
    [header("orderDate")]: formatDay(row.orderDate, locale),
    [header("despatchDate")]: formatDay(row.despatchDate, locale),
    [header("firstName")]: row.firstName ?? "",
    [header("companyName")]: row.companyName ?? "",
    [header("address")]: row.address ?? "",
    [header("channel")]: row.channel ?? "",
    [header("orderStatus")]: row.orderStatus ?? "",
    [header("pallets")]: row.pallets ?? "",
    [header("sku")]: row.sku ?? "",
    [header("qty")]: row.qty ?? "",
    [header("status")]: row.status ?? "",
  }));
}

export default function OutboundOrderBilling({
  year,
  month,
  client,
}: {
  year: number;
  month: number;
  client?: string | null;
}) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: ["finance", "outbound-orders", year, month, client ?? "All"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetOutboundOrders(year, month, client),
  });
  const rows = query.data?.orders ?? [];
  const error = query.error instanceof Error ? query.error.message : null;
  const exportRows = useMemo(() => outboundExportRows(rows, locale, t), [rows, locale, t]);
  const exportColumns = exportRows[0] ? Object.keys(exportRows[0]) : [];

  return (
    <section aria-labelledby="outbound-order-title" className="mt-6 border-t-2 border-ledger-ink pt-3">
      <h2 id="outbound-order-title" className="sr-only">
        {t("finance.outboundOrders.title")}
      </h2>
      <FinanceTablePanel
        title={t("finance.outboundOrders.title")}
        totalRows={rows.length}
        rows={exportRows}
        columns={exportColumns}
        downloadFilename="billing-fulfillment.csv"
        open={open}
        onToggle={() => setOpen((value) => !value)}
        loading={query.isLoading}
        error={error}
      >
        {query.data && rows.length === 0 ? (
          <p className="text-sm text-ledger-ink-3">{t("finance.outboundOrders.empty")}</p>
        ) : null}
        {rows.length > 0 ? (
          <div className="fin-table-wrap max-h-[480px] overflow-auto rounded-lg border border-ledger-rule">
            <table className="fin-table fin-table-catalog fin-table-inbound min-w-[1480px]">
              <thead>
                <tr>
                  <th className="fin-left">{t("finance.outboundOrders.columns.client")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.orderId")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.orderNumber")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.orderDate")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.despatchDate")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.firstName")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.companyName")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.address")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.channel")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.orderStatus")}</th>
                  <th className="fin-right">{t("finance.outboundOrders.columns.pallets")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.sku")}</th>
                  <th className="fin-right">{t("finance.outboundOrders.columns.qty")}</th>
                  <th className="fin-left">{t("finance.outboundOrders.columns.status")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td>{cell(row.client)}</td>
                    <td className="tabular-nums">{row.orderId}</td>
                    <td>{cell(row.orderNumber)}</td>
                    <td>{formatDay(row.orderDate, locale)}</td>
                    <td>{formatDay(row.despatchDate, locale)}</td>
                    <td>{cell(row.firstName)}</td>
                    <td>{cell(row.companyName)}</td>
                    <td>{cell(row.address)}</td>
                    <td>{cell(row.channel)}</td>
                    <td>{cell(row.orderStatus)}</td>
                    <td className="fin-right">{formatQty(row.pallets, locale)}</td>
                    <td>{cell(row.sku)}</td>
                    <td className="fin-right">{formatQty(row.qty, locale)}</td>
                    <td className={statusClass(row.status)}>{cell(row.status)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </FinanceTablePanel>
    </section>
  );
}
