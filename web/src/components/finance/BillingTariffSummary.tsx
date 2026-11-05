"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetGeneralTariff, type GeneralTariffSummary, type GeneralTariffWeekCell } from "@/lib/api";

const CLIENTS = [
  { id: "summary", client: null, labelKey: "finance.generalTariff.clients.summary" },
  { id: "keramer", client: "Keramer", labelKey: "finance.generalTariff.clients.keramer" },
  { id: "landers", client: "Landers", labelKey: "finance.generalTariff.clients.landers" },
  { id: "salonin", client: "Salonin", labelKey: "finance.generalTariff.clients.salonin" },
] as const;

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

export default function BillingTariffSummary({ year, month }: { year: number; month: number }) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { t, locale } = useTranslation();
  const [selected, setSelected] = useState<(typeof CLIENTS)[number]["id"]>("summary");
  const active = CLIENTS.find((item) => item.id === selected) ?? CLIENTS[0];
  const query = useQuery({
    queryKey: ["finance", "general-tariff", year, month, active.client ?? "summary"],
    enabled: !authLoading && isAuthenticated,
    staleTime: 60_000,
    queryFn: () => apiGetGeneralTariff(year, month, active.client),
  });
  const data = query.data;
  const error = query.error instanceof Error ? query.error.message : null;
  const cards = useMemo(() => (data ? [monthlyCard(data, year, month, locale), ...data.cards] : []), [data, year, month, locale]);

  return (
    <section aria-labelledby="billing-summary-title" className="mb-8 mt-6 border-t-2 border-ledger-ink pt-3">
      <h2 id="billing-summary-title" className="mb-4 font-serif text-[20px] font-normal text-ledger-ink">
        {t("finance.generalTariff.title")}
      </h2>
      <div className="mt-4 flex flex-wrap gap-2">
        {CLIENTS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={selected === item.id ? "btn-primary" : "btn-secondary"}
            aria-pressed={selected === item.id}
            onClick={() => setSelected(item.id)}
          >
            {t(item.labelKey)}
          </button>
        ))}
      </div>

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
                <th className="fin-right" rowSpan={2}>
                  {t("finance.generalTariff.columns.fee")}
                </th>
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
                    <td className="fin-right tabular-nums">{formatFee(row.fee, locale)}</td>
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
