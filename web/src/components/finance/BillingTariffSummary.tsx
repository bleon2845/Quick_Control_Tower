"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetGeneralTariff, type GeneralTariffSummary, type GeneralTariffWeekCell } from "@/lib/api";

const CSV_BUTTON =
  "inline-flex items-center gap-1.5 rounded-[3px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs font-semibold text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:cursor-not-allowed disabled:opacity-50";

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
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US", {
    maximumFractionDigits: 0,
  }).format(value);
}

function formatCost(value: number | null, locale: string): string {
  if (value == null) return "$ -";
  return formatFee(value, locale);
}

export default function BillingTariffSummary({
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
  const tariffClient = client && client !== "All" ? client : null;
  const query = useQuery({
    queryKey: ["finance", "general-tariff", year, month, tariffClient ?? "summary"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetGeneralTariff(year, month, tariffClient),
  });
  const data = query.data;
  const error = query.error instanceof Error ? query.error.message : null;
  const showFee = tariffClient !== null;
  const cards = useMemo(() => (data ? [monthlyCard(data, year, month, locale), ...data.cards] : []), [data, year, month, locale]);
  const exportRows = useMemo(
    () => (data ? tariffExportRows(data, locale, showFee, t) : []),
    [data, locale, showFee, t],
  );
  const exportColumns = exportRows[0] ? Object.keys(exportRows[0]) : [];

  return (
    <section aria-labelledby="billing-summary-title" className="mb-8 mt-6 border-t-2 border-ledger-ink pt-3">
      <h2 id="billing-summary-title" className="mb-4 font-serif text-[20px] font-normal text-ledger-ink">
        {t("finance.generalTariff.title")}
      </h2>
      {exportRows.length > 0 ? (
        <div className="mt-4 flex justify-end">
          <TableCsvExportButton
            rows={exportRows}
            columns={exportColumns}
            downloadFilename={`billing-tariff-${tariffClient ?? "summary"}-${year}-${String(month).padStart(2, "0")}.csv`}
            className={CSV_BUTTON}
          />
        </div>
      ) : null}

      {query.isLoading ? (
        <div className="flex h-24 items-center justify-center">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-ledger-ink border-t-transparent" />
        </div>
      ) : null}

      {error ? (
        <p className="mt-4 rounded-[6px] border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</p>
      ) : null}

      {data && data.items.length === 0 ? (
        <p className="mt-4 text-sm text-ledger-ink-3">{t("finance.generalTariff.empty")}</p>
      ) : null}

      {data && data.items.length > 0 ? (
        <div className="fin-table-wrap mt-4 rounded-lg border border-ledger-rule">
          <table className="fin-table fin-table-catalog fin-table-summary min-w-[960px]">
            <thead>
              <tr>
                <th className="fin-left" rowSpan={2}>
                  {t("finance.generalTariff.columns.service")}
                </th>
                <th className="fin-left" rowSpan={2}>
                  {t("finance.generalTariff.columns.item")}
                </th>
                {showFee ? (
                  <th className="fin-right" rowSpan={2}>
                    {t("finance.generalTariff.columns.fee")}
                  </th>
                ) : null}
                {data.weeks.map((week) => (
                  <th key={week.start} className="fin-left fin-week-start" colSpan={3}>
                    {week.label}
                  </th>
                ))}
              </tr>
              <tr>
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
                  <tr
                    key={`${row.service}-${row.item}-${index}`}
                    className={showService ? "fin-service-start" : undefined}
                  >
                    <td>{showService ? row.service : ""}</td>
                    <td>{row.item}</td>
                    {showFee ? (
                      <td className="fin-right tabular-nums">{row.fee == null ? "—" : formatFee(row.fee, locale)}</td>
                    ) : null}
                    {row.weeks.map((cell, weekIndex) => (
                      <WeekCells
                        key={`${row.item}-${data.weeks[weekIndex]?.start ?? weekIndex}`}
                        cell={cell}
                        locale={locale}
                      />
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}

      {cards.length > 0 ? (
        <ul className="mt-4 flex w-full gap-3">
          {cards.map((card) => (
            <li key={card.label} className="min-w-0 flex-1 rounded-lg border border-ledger-rule bg-white">
              <p className="border-b border-ledger-rule px-3 py-2 text-center text-xs font-semibold text-ledger-ink">
                {card.label}
              </p>
              <table className="fin-table fin-table-catalog w-full">
                <thead>
                  <tr>
                    <th className="fin-left">{t("finance.generalTariff.card.item")}</th>
                    <th className="fin-right">{t("finance.generalTariff.card.cost")}</th>
                  </tr>
                </thead>
                <tbody>
                  {card.lines.map((line) => (
                    <tr key={line.item} className={line.item === "Total" ? "fin-total-row" : undefined}>
                      <td>{line.item}</td>
                      <td className="fin-right tabular-nums">{formatCost(line.cost, locale)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function monthlyCard(data: GeneralTariffSummary, year: number, month: number, locale: string) {
  const label = new Intl.DateTimeFormat(locale === "es" ? "es-CO" : "en-US", {
    month: "long",
    year: "numeric",
  }).format(new Date(year, month - 1, 1));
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

function tariffExportRows(
  data: GeneralTariffSummary,
  locale: string,
  showFee: boolean,
  t: (key: string) => string,
): Record<string, unknown>[] {
  const service = t("finance.generalTariff.columns.service").toUpperCase();
  const item = t("finance.generalTariff.columns.item").toUpperCase();
  const fee = t("finance.generalTariff.columns.fee").toUpperCase();
  const quantity = t("finance.generalTariff.columns.quantity").toUpperCase();
  const orders = t("finance.generalTariff.columns.orders").toUpperCase();
  const monthly = t("finance.generalTariff.columns.monthly").toUpperCase();
  return data.items.map((row) => {
    const record: Record<string, unknown> = {
      [service]: row.service,
      [item]: row.item,
    };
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
      <th className="fin-right fin-week-start">{t("finance.generalTariff.columns.quantity")}</th>
      <th className="fin-right">{t("finance.generalTariff.columns.orders")}</th>
      <th className="fin-right">{t("finance.generalTariff.columns.monthly")}</th>
    </>
  );
}

function WeekCells({ cell, locale }: { cell: GeneralTariffWeekCell; locale: string }) {
  return (
    <>
      <td className="fin-right fin-week-start tabular-nums">{formatQty(cell.quantity, locale)}</td>
      <td className="fin-right tabular-nums">{formatQty(cell.orders, locale)}</td>
      <td className="fin-right tabular-nums">{formatCost(cell.monthly, locale)}</td>
    </>
  );
}
