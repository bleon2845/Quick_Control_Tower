"use client";

import { Fragment, useCallback, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, ChevronDown, MapPin } from "lucide-react";
import TableCsvExportButton from "@/shared/ui/table-csv-export-button";
import { SectionTitle } from "@/shared/ui/section-title";
import {
  apiGetBrokerageServicesPanel,
  type TransportServicesPanel,
  type TransportServicesReviewBucket,
  type TransportServicesTableRow,
} from "@/lib/api";
import { fetchAllTablePages } from "@/lib/exportTableCsv";
import { formatNumber } from "@/lib/kpiFormat";

function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}
import { useTranslation } from "@/i18n/LanguageProvider";
import type { BrokerageFilterState } from "@/types/brokerage";

const PAGE_SIZE = 100;
const CUSTOMERS_PATH = "/platform/finances/settings/customers";

type TransportServicesReportProps = {
  filters: BrokerageFilterState;
};

function missingCell(value: string | null | undefined, missing: boolean): string {
  const text = (value || "").trim();
  if (!text) return missing ? "Missing" : "—";
  return text;
}

function reviewLabel(
  bucket: TransportServicesReviewBucket | undefined,
  isOpen: boolean | undefined,
  t: (key: string) => string,
): string {
  if (!isOpen) return t("brokerage.services.reviewClosed");
  if (bucket === "priorMonth") return t("brokerage.services.reviewPriorMonth");
  if (bucket === "older") return t("brokerage.services.reviewOlder");
  return t("brokerage.services.reviewCurrentMonth");
}

function serviceRowsToGrid(
  rows: TransportServicesTableRow[],
  t: (key: string) => string,
): Record<string, unknown>[] {
  return rows.map((row) => ({
    Source: row.dataOrigin || "—",
    Line: row.line || "—",
    "Service Numb": row.serviceNumber || "—",
    Date: row.serviceDate || "—",
    Status: row.status || "—",
    "Days Open": row.daysOpen == null ? "—" : formatNumber(row.daysOpen),
    Review: reviewLabel(row.reviewBucket, row.isOpen, t),
    Amount: row.amount == null ? "—" : formatUsd(row.amount),
    Client: row.client || "—",
    BDM: missingCell(row.bdm, !row.catalogMatched || row.missingBdm || !row.bdm),
    "Assigned BDM": missingCell(
      row.assignedBdm,
      !row.catalogMatched || row.missingAssignedBdm || !row.assignedBdm,
    ),
    Matched: row.catalogMatched ? "Yes" : "No",
    "Sales Rep": row.salesRep || "—",
    _missingBdm: !row.catalogMatched || row.missingBdm || !row.bdm,
    _missingAssignedBdm: !row.catalogMatched || row.missingAssignedBdm || !row.assignedBdm,
    _unmatched: !row.catalogMatched,
    _reviewBucket: row.isOpen ? row.reviewBucket : null,
    _isOpen: Boolean(row.isOpen),
  }));
}

function fill(template: string, values: Record<string, ReactNode>): ReactNode {
  return template.split(/(\{\w+\})/g).map((part, i) => {
    const match = /^\{(\w+)\}$/.exec(part);
    return <Fragment key={i}>{match ? values[match[1]] : part}</Fragment>;
  });
}

/** Primus + QuickApp services for Summary, with catalog BDM match alert. */
export default function TransportServicesReport({ filters }: TransportServicesReportProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(true);
  const [clientsOpen, setClientsOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<TransportServicesPanel | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (targetPage: number, signal: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const next = await apiGetBrokerageServicesPanel(filters, targetPage, PAGE_SIZE, signal);
        setData(next);
        setPage(next.table.page);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Failed to load services");
      } finally {
        setLoading(false);
      }
    },
    [filters],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(1, controller.signal);
    return () => controller.abort();
  }, [load]);

  const gridRows = serviceRowsToGrid(data?.table.rows ?? [], t);
  const columns = [
    "Source",
    "Line",
    "Service Numb",
    "Date",
    "Status",
    "Days Open",
    "Review",
    "Amount",
    "Client",
    "BDM",
    "Assigned BDM",
    "Matched",
    "Sales Rep",
  ];
  const totalPages = data?.table.totalPages ?? 0;
  const totalRows = data?.table.totalRows ?? 0;
  const unmatchedCount = data?.alert.unmatchedClientCount ?? 0;
  const unmatchedClients = data?.alert.unmatchedClients ?? [];
  const openCurrent = data?.alert.openCurrentMonthCount ?? 0;
  const openPrior = data?.alert.openPriorMonthCount ?? 0;
  const openOlder = data?.alert.openOlderCount ?? 0;

  const fetchAllRowsForExport = useCallback(
    (signal: AbortSignal) =>
      fetchAllTablePages(
        totalRows,
        async (exportPage, pageSize, exportSignal) => {
          const panel = await apiGetBrokerageServicesPanel(
            filters,
            exportPage,
            pageSize,
            exportSignal,
          );
          return {
            rows: serviceRowsToGrid(panel.table.rows, t).map((row) => {
              const {
                _missingBdm: _a,
                _missingAssignedBdm: _b,
                _unmatched: _c,
                _reviewBucket: _d,
                _isOpen: _e,
                ...rest
              } = row;
              return rest;
            }),
          };
        },
        signal,
      ),
    [filters, totalRows, t],
  );

  const strong = (text: string) => <strong className="font-semibold text-cabina-t1">{text}</strong>;

  return (
    <section className="mt-6 space-y-4">
      <SectionTitle title={t("brokerage.services.title")} />

      <p className="text-[12.5px] text-cabina-t2">{t("brokerage.services.scopeNote")}</p>

      <div className="flex flex-wrap gap-2">
        <span className="rounded-lg border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-[12px] text-cabina-t1">
          {fill(t("brokerage.services.openCurrentChip"), { n: formatNumber(openCurrent) })}
        </span>
        <span className="rounded-lg border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-[12px] font-semibold text-cabina-t1">
          {fill(t("brokerage.services.openPriorChip"), { n: formatNumber(openPrior) })}
        </span>
        <span className="rounded-lg border border-[#A8332B]/30 bg-error-wash px-3 py-1.5 text-[12px] font-semibold text-error-ink">
          {fill(t("brokerage.services.openOlderChip"), { n: formatNumber(openOlder) })}
        </span>
      </div>

      {unmatchedCount > 0 ? (
        <article className="flex flex-col gap-3 rounded-xl border border-cabina-b1 bg-cabina-s1 p-5">
          <div className="flex items-start gap-3.5">
            <span className="grid h-[52px] min-w-[52px] shrink-0 place-items-center rounded-[10px] bg-error-wash px-2 font-display text-[28px] font-bold leading-none text-error-ink">
              {unmatchedCount}
            </span>
            <div>
              <h4 className="text-[14.5px] font-semibold leading-snug text-cabina-t1">
                {t("brokerage.services.unmatchedTitle")}
              </h4>
              <p className="mt-0.5 text-[13px] text-cabina-t2">
                {t("brokerage.services.unmatchedDesc")}
              </p>
            </div>
          </div>

          <p className="flex items-start gap-2 rounded-lg border border-cabina-b1 bg-cabina-s2 px-2.5 py-2 text-[12.5px] text-cabina-t2">
            <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cabina-t3" aria-hidden />
            <span>
              {fill(t("brokerage.services.unmatchedWhere"), {
                place: strong(t("brokerage.services.customersPlace")),
                fieldBdm: strong("BDM"),
                fieldAssigned: strong("Assigned BDM"),
              })}
            </span>
          </p>

          <div className="mt-auto flex flex-wrap items-center gap-4 pt-1">
            <Link
              href={CUSTOMERS_PATH}
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-quick-yellow px-3.5 text-[13px] font-semibold text-quick-black transition-colors hover:bg-quick-yellow-light"
            >
              {t("brokerage.services.updateCustomers")}
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
            </Link>
            <button
              type="button"
              aria-expanded={clientsOpen}
              aria-controls="transport-unmatched-clients"
              onClick={() => setClientsOpen((value) => !value)}
              className="inline-flex min-h-9 items-center gap-1.5 text-[13px] font-semibold text-cabina-t1 underline decoration-cabina-b2 underline-offset-[3px] hover:decoration-cabina-t1"
            >
              {clientsOpen
                ? t("brokerage.services.hideClients")
                : t("brokerage.services.viewClients")}
              <ChevronDown
                className={`h-3.5 w-3.5 transition-transform ${clientsOpen ? "rotate-180" : ""}`}
                aria-hidden
              />
            </button>
          </div>

          {clientsOpen ? (
            <div id="transport-unmatched-clients" className="mt-2 overflow-hidden rounded-lg border border-cabina-b1">
              <table className="min-w-full text-left text-[12.5px]">
                <thead className="bg-cabina-s2 text-[10.5px] font-semibold uppercase tracking-wide text-cabina-t3">
                  <tr>
                    <th className="px-3 py-2">{t("brokerage.services.colClient")}</th>
                    <th className="px-3 py-2">{t("brokerage.services.colServices")}</th>
                    <th className="px-3 py-2">{t("brokerage.services.colOrigins")}</th>
                  </tr>
                </thead>
                <tbody>
                  {unmatchedClients.map((item) => (
                    <tr key={item.client} className="border-t border-cabina-b1">
                      <td className="px-3 py-2 font-semibold text-error-ink">{item.client}</td>
                      <td className="px-3 py-2 tabular-nums text-cabina-t1">
                        {formatNumber(item.serviceCount)}
                      </td>
                      <td className="px-3 py-2 text-cabina-t2">{item.origins.join(" · ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </article>
      ) : null}

      {error ? <p className="rounded-lg border border-error-ink bg-error-wash px-4 py-3 text-sm text-error-ink" role="alert">{error}</p> : null}

      <section className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-3">
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("brokerage.services.tableTitle")}</h3>
          <div className="flex items-center gap-2">
            <TableCsvExportButton
              rows={gridRows.map(({ _missingBdm, _missingAssignedBdm, _unmatched, _reviewBucket, _isOpen, ...rest }) => rest)}
              columns={columns}
              totalRows={totalRows}
              downloadFilename="transport-services.csv"
              fetchAllRows={fetchAllRowsForExport}
              className="inline-flex h-8 items-center rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[12px] font-medium text-cabina-t1"
            />
            <button type="button" onClick={() => setOpen((value) => !value)} className="h-8 rounded-lg border border-cabina-b2 px-3 text-[12px] font-medium text-cabina-t1">
              {open ? "Hide" : "Show"}
            </button>
          </div>
        </div>
        {open ? gridRows.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="finance-cabina-table min-w-full text-left text-[12.5px]">
                <thead className="border-b-2 border-th-accent bg-th-bg text-[12px] font-semibold text-th-tx">
                  <tr>
                    {columns.map((column) => (
                      <th key={column} className="whitespace-nowrap px-3 py-2">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {gridRows.map((row, index) => (
                    <tr
                      key={`${String(row.Source)}-${String(row["Service Numb"])}-${index}`}
                      className="border-t border-cabina-b1"
                    >
                      {columns.map((column) => {
                        const value = String(row[column] ?? "—");
                        const isBdm = column === "BDM";
                        const isAssigned = column === "Assigned BDM";
                        const isMatched = column === "Matched";
                        const isReview = column === "Review";
                        const danger =
                          (isBdm && Boolean(row._missingBdm)) ||
                          (isAssigned && Boolean(row._missingAssignedBdm)) ||
                          (isMatched && Boolean(row._unmatched)) ||
                          (column === "Client" && Boolean(row._unmatched));
                        const reviewOlder = isReview && row._reviewBucket === "older";
                        const reviewPrior = isReview && row._reviewBucket === "priorMonth";
                        return (
                          <td
                            key={column}
                            className={`whitespace-nowrap px-3 py-2 tabular-nums ${
                              danger
                                ? "bg-error-wash font-semibold text-error-ink"
                                : reviewOlder
                                  ? "bg-error-wash font-semibold text-error-ink"
                                  : reviewPrior
                                    ? "font-semibold text-cabina-t1"
                                    : "text-cabina-t1"
                            }`}
                          >
                            {value}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {totalPages > 1 ? (
              <div className="finance-grid-pagination">
                <span>
                  Page {page} of {totalPages}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={page <= 1 || loading}
                    onClick={() => void load(page - 1, new AbortController().signal)}
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages || loading}
                    onClick={() => void load(page + 1, new AbortController().signal)}
                  >
                    Next
                  </button>
                </div>
              </div>
            ) : null}
          </>
        ) : (
          <p className="px-4 py-8 text-center text-sm text-cabina-t2">{t("brokerage.services.empty")}</p>
        ) : null}
      </section>
    </section>
  );
}
