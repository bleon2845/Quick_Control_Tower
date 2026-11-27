"use client";

import { useMemo, useState, type ReactNode } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetInboundAsns, apiGetOutboundOrders } from "@/lib/api";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import type { InboundAsnRow } from "@/types/import-documents";
import type { OutboundOrderRow } from "@/types/finance";

const csvClass =
  "inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1";

function formatDay(value: string | null, locale: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(locale === "es" ? "es-CO" : "en-US", { year: "numeric", month: "short", day: "numeric" }).format(date);
}

function formatQty(value: number | null, locale: string): string {
  if (value == null) return "—";
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US", { maximumFractionDigits: 0 }).format(value);
}

function cell(value: string | null): string {
  return value?.trim() ? value : "—";
}

function statusClass(status: string | null): string {
  return status === "Invoiced" ? "font-semibold text-[#1F6F4A]" : "font-semibold text-[#A8332B]";
}

export function BillingOrderTables({ year, month, client }: { year: number; month: number; client?: string | null }) {
  return (
    <>
      <InboundTable year={year} month={month} client={client} />
      <OutboundTable year={year} month={month} client={client} />
    </>
  );
}

function InboundTable({ year, month, client }: { year: number; month: number; client?: string | null }) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const query = useQuery({
    queryKey: ["finance", "inbound-asns", year, month, client ?? "All"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetInboundAsns(year, month, client),
  });
  const rows = query.data?.asns ?? [];
  const exportRows = useMemo(() => inboundExportRows(rows, locale, t), [rows, locale, t]);
  const columns = [
    t("finance.inboundAsn.columns.client"),
    t("finance.inboundAsn.columns.id"),
    t("finance.inboundAsn.columns.poReference"),
    t("finance.inboundAsn.columns.billOfLading"),
    t("finance.inboundAsn.columns.container"),
    t("finance.inboundAsn.columns.packageType"),
    t("finance.inboundAsn.columns.packages"),
    t("finance.inboundAsn.columns.comments"),
    t("finance.inboundAsn.columns.goodsInType"),
    t("finance.inboundAsn.columns.lines"),
    t("finance.inboundAsn.columns.qtyUnits"),
    t("finance.inboundAsn.columns.goodsQty"),
    t("finance.inboundAsn.columns.dateBooked"),
    t("finance.inboundAsn.columns.status"),
  ];
  return (
    <Disclosure
      title={t("finance.inboundAsn.title")}
      note={t("finance.inboundAsn.rateNote")}
      filename="billing-inbound.csv"
      rows={exportRows}
      columns={exportRows[0] ? Object.keys(exportRows[0]) : []}
      loading={query.isLoading}
      error={query.error instanceof Error ? query.error.message : null}
      onRetry={() => query.refetch()}
      empty={Boolean(query.data && rows.length === 0)}
      emptyTitle={t("finance.inboundAsn.empty")}
    >
      <FlatTable
        columns={columns}
        numeric={new Set([6, 9, 10, 11])}
        mono={new Set([0, 1])}
        rows={rows.map((row) => inboundCells(row, locale))}
        statusIndex={13}
      />
    </Disclosure>
  );
}

function OutboundTable({ year, month, client }: { year: number; month: number; client?: string | null }) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const query = useQuery({
    queryKey: ["finance", "outbound-orders", year, month, client ?? "All"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetOutboundOrders(year, month, client),
  });
  const rows = query.data?.orders ?? [];
  const exportRows = useMemo(() => outboundExportRows(rows, locale, t), [rows, locale, t]);
  const columns = [
    t("finance.outboundOrders.columns.client"),
    t("finance.outboundOrders.columns.orderId"),
    t("finance.outboundOrders.columns.orderNumber"),
    t("finance.outboundOrders.columns.orderDate"),
    t("finance.outboundOrders.columns.despatchDate"),
    t("finance.outboundOrders.columns.firstName"),
    t("finance.outboundOrders.columns.companyName"),
    t("finance.outboundOrders.columns.address"),
    t("finance.outboundOrders.columns.channel"),
    t("finance.outboundOrders.columns.orderStatus"),
    t("finance.outboundOrders.columns.pallets"),
    t("finance.outboundOrders.columns.sku"),
    t("finance.outboundOrders.columns.qty"),
    t("finance.outboundOrders.columns.status"),
  ];
  return (
    <Disclosure
      title={t("finance.outboundOrders.title")}
      filename="billing-fulfillment.csv"
      rows={exportRows}
      columns={exportRows[0] ? Object.keys(exportRows[0]) : []}
      loading={query.isLoading}
      error={query.error instanceof Error ? query.error.message : null}
      onRetry={() => query.refetch()}
      empty={Boolean(query.data && rows.length === 0)}
      emptyTitle={t("finance.outboundOrders.empty")}
    >
      <FlatTable
        columns={columns}
        numeric={new Set([10, 12])}
        mono={new Set([0, 1, 2])}
        rows={rows.map((row) => outboundCells(row, locale))}
        statusIndex={13}
      />
    </Disclosure>
  );
}

function inboundCells(row: InboundAsnRow, locale: string): string[] {
  return [
    cell(row.client),
    String(row.id),
    cell(row.poReference),
    cell(row.billOfLading),
    cell(row.containerSize),
    cell(row.packageType),
    formatQty(row.packageCount, locale),
    cell(row.comments),
    cell(row.goodsInType),
    formatQty(row.lines, locale),
    formatQty(row.qtyUnits, locale),
    formatQty(row.goodsQty, locale),
    formatDay(row.dateBooked, locale),
    cell(row.status),
  ];
}

function outboundCells(row: OutboundOrderRow, locale: string): string[] {
  return [
    cell(row.client),
    String(row.orderId),
    cell(row.orderNumber),
    formatDay(row.orderDate, locale),
    formatDay(row.despatchDate, locale),
    cell(row.firstName),
    cell(row.companyName),
    cell(row.address),
    cell(row.channel),
    cell(row.orderStatus),
    formatQty(row.pallets, locale),
    cell(row.sku),
    formatQty(row.qty, locale),
    cell(row.status),
  ];
}

function inboundExportRows(rows: InboundAsnRow[], locale: string, t: (key: string) => string): Record<string, unknown>[] {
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

function outboundExportRows(rows: OutboundOrderRow[], locale: string, t: (key: string) => string): Record<string, unknown>[] {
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

function Disclosure({
  title,
  note,
  filename,
  rows,
  columns,
  loading,
  error,
  onRetry,
  empty,
  emptyTitle,
  children,
}: {
  title: string;
  note?: string;
  filename: string;
  rows: Record<string, unknown>[];
  columns: string[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  empty: boolean;
  emptyTitle: string;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <section className="mt-3 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <header className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div>
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
          {note ? <p className="text-[12px] text-cabina-t2">{note}</p> : null}
        </div>
        <div className="flex items-center gap-2">
          <TableCsvExportButton rows={rows} columns={columns} downloadFilename={filename} className={csvClass} />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className={`inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 ${cabinaFocus}`}
            aria-expanded={open}
          >
            {open ? <ChevronUp className="h-4 w-4" aria-hidden /> : <ChevronDown className="h-4 w-4" aria-hidden />}
            {open ? t("finance.board.hide") : t("finance.board.show")}
          </button>
        </div>
      </header>
      {open ? (
        <div className="border-t border-cabina-b1 p-3">
          {loading ? <BlockSkeleton /> : null}
          {error ? <ErrorState title={t("finance.board.tableErrorTitle")} detail={error} retryLabel={t("finance.board.retry")} onRetry={onRetry} /> : null}
          {empty ? <EmptyState title={emptyTitle} detail={t("finance.board.tableEmptyDetail")} /> : null}
          {!loading && !error && !empty ? children : null}
        </div>
      ) : null}
    </section>
  );
}

function FlatTable({
  columns,
  rows,
  numeric,
  mono,
  statusIndex,
}: {
  columns: string[];
  rows: string[][];
  numeric: Set<number>;
  mono: Set<number>;
  statusIndex: number;
}) {
  return (
    <div className="max-h-[420px] overflow-auto">
      <table className="finance-cabina-table w-max min-w-full border-collapse text-[13px]">
        <thead className="sticky top-0 z-[1]">
          <tr className="border-b-2 border-th-accent bg-th-bg text-left text-[12px] font-semibold text-th-tx">
            {columns.map((column, index) => (
              <th key={column} className={`h-9 whitespace-nowrap px-3 ${numeric.has(index) ? "text-right" : ""}`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={`${row[1]}-${rowIndex}`} className="border-b border-cabina-b1 last:border-0">
              {row.map((value, index) => (
                <td
                  key={`${columns[index]}-${rowIndex}`}
                  className={`h-11 whitespace-nowrap px-3 text-cabina-t1 ${numeric.has(index) ? "text-right font-semibold tabular-nums" : ""} ${mono.has(index) ? "font-mono text-[12px]" : ""} ${index === statusIndex ? statusClass(value === "—" ? null : value) : ""}`}
                >
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
