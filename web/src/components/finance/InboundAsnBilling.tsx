"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import FinanceTablePanel from "@/components/finance/FinanceTablePanel";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetInboundAsns } from "@/lib/api";
import type { InboundAsnRow } from "@/types/import-documents";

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

function inboundExportRows(
  rows: InboundAsnRow[],
  locale: string,
  t: (key: string) => string,
): Record<string, unknown>[] {
  const header = (key: string) => t(`finance.inboundAsn.columns.${key}`).toUpperCase();
  return rows.map((row) => ({
    [header("client")]: row.client ?? "",
    [header("id")]: row.id,
    [header("poReference")]: row.poReference ?? "",
    [header("billOfLading")]: row.billOfLading ?? "",
    [header("container")]: row.containerSize ?? "",
    [header("packageType")]: row.packageType ?? "",
    [header("packages")]: row.packageCount ?? "",
    [header("comments")]: row.comments ?? "",
    [header("goodsInType")]: row.goodsInType ?? "",
    [header("lines")]: row.lines,
    [header("qtyUnits")]: row.qtyUnits ?? "",
    [header("goodsQty")]: row.goodsQty ?? "",
    [header("dateBooked")]: formatDay(row.dateBooked, locale),
    [header("status")]: row.status ?? "",
  }));
}

function cell(value: string | null): string {
  return value?.trim() ? value : "—";
}

function statusClass(status: string | null): string {
  return status === "Invoiced" ? "fin-pos" : "fin-neg";
}

export default function InboundAsnBilling({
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
    queryKey: ["finance", "inbound-asns", year, month, client ?? "All"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetInboundAsns(year, month, client),
  });
  const rows = query.data?.asns ?? [];
  const error = query.error instanceof Error ? query.error.message : null;
  const exportRows = useMemo(() => inboundExportRows(rows, locale, t), [rows, locale, t]);
  const exportColumns = exportRows[0] ? Object.keys(exportRows[0]) : [];

  return (
    <section aria-labelledby="inbound-asn-title" className="mt-6 border-t-2 border-ledger-ink pt-3">
      <h2 id="inbound-asn-title" className="sr-only">
        {t("finance.inboundAsn.title")}
      </h2>
      <p className="mb-3 text-sm leading-relaxed text-ledger-ink-2">
        This table includes the Receiving and Inbound values from the rate card.
      </p>
      <FinanceTablePanel
        title={t("finance.inboundAsn.title")}
        totalRows={rows.length}
        rows={exportRows}
        columns={exportColumns}
        downloadFilename="billing-inbound.csv"
        open={open}
        onToggle={() => setOpen((value) => !value)}
        loading={query.isLoading}
        error={error}
      >
        {query.data && rows.length === 0 ? (
          <p className="text-sm text-ledger-ink-3">{t("finance.inboundAsn.empty")}</p>
        ) : null}
        {rows.length > 0 ? (
          <div className="fin-table-wrap rounded-lg border border-ledger-rule">
            <table className="fin-table fin-table-catalog fin-table-inbound min-w-[1280px]">
              <thead>
                <tr>
                  <th className="fin-left">{t("finance.inboundAsn.columns.client")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.id")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.poReference")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.billOfLading")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.container")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.packageType")}</th>
                  <th className="fin-right">{t("finance.inboundAsn.columns.packages")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.comments")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.goodsInType")}</th>
                  <th className="fin-right">{t("finance.inboundAsn.columns.lines")}</th>
                  <th className="fin-right">{t("finance.inboundAsn.columns.qtyUnits")}</th>
                  <th className="fin-right">{t("finance.inboundAsn.columns.goodsQty")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.dateBooked")}</th>
                  <th className="fin-left">{t("finance.inboundAsn.columns.status")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td>{cell(row.client)}</td>
                    <td className="tabular-nums">{row.id}</td>
                    <td>{cell(row.poReference)}</td>
                    <td>{cell(row.billOfLading)}</td>
                    <td>{cell(row.containerSize)}</td>
                    <td>{cell(row.packageType)}</td>
                    <td className="fin-right">{formatQty(row.packageCount, locale)}</td>
                    <td>{cell(row.comments)}</td>
                    <td>{cell(row.goodsInType)}</td>
                    <td className="fin-right">{formatQty(row.lines, locale)}</td>
                    <td className="fin-right">{formatQty(row.qtyUnits, locale)}</td>
                    <td className="fin-right">{formatQty(row.goodsQty, locale)}</td>
                    <td>{formatDay(row.dateBooked, locale)}</td>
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
