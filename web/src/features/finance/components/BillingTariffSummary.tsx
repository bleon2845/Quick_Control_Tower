"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetGeneralTariff, type GeneralTariffSummary, type GeneralTariffWeekCell } from "@/lib/api";
import { SectionTitle } from "@/shared/ui/section-title";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";

const csvClass =
  "inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1";

function formatFee(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatQty(value: number | null, locale: string): string {
  if (value == null) return "—";
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US", { maximumFractionDigits: 0 }).format(value);
}

function formatCost(value: number | null, locale: string): string {
  if (value == null) return "$ -";
  return formatFee(value, locale);
}

export function BillingTariffSummary({ year, month, client }: { year: number; month: number; client?: string | null }) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const tariffClient = client && client !== "All" ? client : null;
  const query = useQuery({
    queryKey: ["finance", "general-tariff", year, month, tariffClient ?? "summary"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetGeneralTariff(year, month, tariffClient),
  });
  const data = query.data;
  const showFee = tariffClient !== null;
  const cards = useMemo(() => (data ? [monthlyCard(data, year, month, locale), ...data.cards] : []), [data, year, month, locale]);
  const exportRows = useMemo(() => (data ? tariffExportRows(data, locale, showFee, t) : []), [data, locale, showFee, t]);
  const exportColumns = exportRows[0] ? Object.keys(exportRows[0]) : [];

  return (
    <section className="mt-6">
      <SectionTitle
        title={t("finance.generalTariff.title")}
        actions={
          exportRows.length > 0 ? (
            <TableCsvExportButton
              rows={exportRows}
              columns={exportColumns}
              downloadFilename={`billing-tariff-${tariffClient ?? "summary"}-${year}-${String(month).padStart(2, "0")}.csv`}
              className={csvClass}
            />
          ) : null
        }
      />
      {query.isLoading ? <BlockSkeleton /> : null}
      {query.error ? (
        <ErrorState
          title={t("finance.board.tableErrorTitle")}
          detail={query.error instanceof Error ? query.error.message : t("finance.board.tableError")}
          retryLabel={t("finance.board.retry")}
          onRetry={() => query.refetch()}
        />
      ) : null}
      {data && data.items.length === 0 ? <EmptyState title={t("finance.generalTariff.empty")} detail={t("finance.board.tableEmptyDetail")} /> : null}
      {data && data.items.length > 0 ? (
        <div className="max-h-[420px] overflow-auto rounded-xl border border-cabina-b1 bg-cabina-s1">
          <table className="finance-cabina-table w-max min-w-full border-collapse text-[13px]">
            <thead className="sticky top-0 z-[1]">
              <tr className="bg-th-bg text-left text-[12px] font-semibold text-th-tx">
                <th className="h-9 whitespace-nowrap px-3" rowSpan={2}>{t("finance.generalTariff.columns.service")}</th>
                <th className="h-9 whitespace-nowrap px-3" rowSpan={2}>{t("finance.generalTariff.columns.item")}</th>
                {showFee ? <th className="h-9 whitespace-nowrap px-3 text-right" rowSpan={2}>{t("finance.generalTariff.columns.fee")}</th> : null}
                {data.weeks.map((week) => (
                  <th key={week.start} className="h-9 whitespace-nowrap border-l border-white/10 px-3 text-center" colSpan={3}>
                    {week.label}
                  </th>
                ))}
              </tr>
              <tr className="bg-th-bg text-[12px] font-semibold text-th-tx">
                {data.weeks.map((week) => (
                  <WeekColumns key={week.start} t={t} />
                ))}
              </tr>
            </thead>
            <tbody>
              {data.items.map((row, index) => {
                const previous = data.items[index - 1];
                const showService = !previous || previous.service !== row.service;
                return (
                  <tr key={`${row.service}-${row.item}-${index}`} className="border-b border-cabina-b1 last:border-0">
                    <td className="h-11 whitespace-nowrap px-3 font-semibold text-cabina-t1">{showService ? row.service : ""}</td>
                    <td className="h-11 whitespace-nowrap px-3 text-cabina-t1">{row.item}</td>
                    {showFee ? <td className="h-11 whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{row.fee == null ? "—" : formatFee(row.fee, locale)}</td> : null}
                    {row.weeks.map((cell, weekIndex) => (
                      <WeekCells key={`${row.item}-${data.weeks[weekIndex]?.start ?? weekIndex}`} cell={cell} locale={locale} />
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
      {cards.length > 0 ? (
        <div className="mt-3 overflow-x-auto">
          <div className="grid w-full gap-2" style={{ gridTemplateColumns: `repeat(${cards.length}, minmax(12rem, 1fr))` }}>
            {cards.map((card) => (
              <article key={card.label} className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1">
                <p className="border-b border-cabina-b1 px-3 py-2 text-center text-[12.5px] font-semibold text-cabina-t1">{card.label}</p>
                <table className="finance-cabina-table w-full border-collapse text-[13px]">
                  <thead>
                    <tr className="bg-th-bg text-[12px] font-semibold text-th-tx">
                      <th className="h-9 whitespace-nowrap px-3 text-left">{t("finance.generalTariff.card.item")}</th>
                      <th className="h-9 whitespace-nowrap px-3 text-right">{t("finance.generalTariff.card.cost")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {card.lines.map((line) => (
                      <tr key={line.item} className={`border-b border-cabina-b1 last:border-0 ${line.item === "Total" ? "bg-cabina-s2 font-semibold" : ""}`}>
                        <td className="h-11 whitespace-nowrap px-3 text-cabina-t1">{line.item}</td>
                        <td className="h-11 whitespace-nowrap px-3 text-right tabular-nums text-cabina-t1">{formatCost(line.cost, locale)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </article>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}

function monthlyCard(data: GeneralTariffSummary, year: number, month: number, locale: string) {
  const label = new Intl.DateTimeFormat(locale === "es" ? "es-CO" : "en-US", { month: "long", year: "numeric" }).format(new Date(year, month - 1, 1));
  const names = data.cards[0]?.lines.map((line) => line.item) ?? [];
  return {
    label: label.charAt(0).toUpperCase() + label.slice(1),
    lines: names.map((item) => {
      const amounts = data.cards.flatMap((card) => {
        const cost = card.lines.find((line) => line.item === item)?.cost;
        return cost == null ? [] : [cost];
      });
      return { item, cost: amounts.length > 0 ? amounts.reduce((sum, cost) => sum + cost, 0) : null };
    }),
  };
}

function tariffExportRows(data: GeneralTariffSummary, locale: string, showFee: boolean, t: (key: string) => string): Record<string, unknown>[] {
  const service = t("finance.generalTariff.columns.service").toUpperCase();
  const item = t("finance.generalTariff.columns.item").toUpperCase();
  const fee = t("finance.generalTariff.columns.fee").toUpperCase();
  const quantity = t("finance.generalTariff.columns.quantity").toUpperCase();
  const orders = t("finance.generalTariff.columns.orders").toUpperCase();
  const monthly = t("finance.generalTariff.columns.monthly").toUpperCase();
  return data.items.map((row) => {
    const record: Record<string, unknown> = { [service]: row.service, [item]: row.item };
    if (showFee) record[fee] = row.fee == null ? "" : formatFee(row.fee, locale);
    data.weeks.forEach((week, index) => {
      const cell = row.weeks[index];
      record[`${week.label} ${quantity}`] = cell?.quantity ?? "";
      record[`${week.label} ${orders}`] = cell?.orders ?? "";
      record[`${week.label} ${monthly}`] = cell?.monthly == null ? "" : formatCost(cell.monthly, locale);
    });
    return record;
  });
}

function WeekColumns({ t }: { t: (key: string) => string }) {
  return (
    <>
      <th className="h-9 whitespace-nowrap border-l border-white/10 px-3 text-right">{t("finance.generalTariff.columns.quantity")}</th>
      <th className="h-9 whitespace-nowrap px-3 text-right">{t("finance.generalTariff.columns.orders")}</th>
      <th className="h-9 whitespace-nowrap px-3 text-right">{t("finance.generalTariff.columns.monthly")}</th>
    </>
  );
}

function WeekCells({ cell, locale }: { cell: GeneralTariffWeekCell; locale: string }) {
  return (
    <>
      <td className="h-11 whitespace-nowrap border-l border-cabina-b1 px-3 text-right tabular-nums text-cabina-t1">{formatQty(cell.quantity, locale)}</td>
      <td className="h-11 whitespace-nowrap px-3 text-right tabular-nums text-cabina-t1">{formatQty(cell.orders, locale)}</td>
      <td className="h-11 whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{formatCost(cell.monthly, locale)}</td>
    </>
  );
}
