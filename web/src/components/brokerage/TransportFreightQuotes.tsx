"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import FinanceGrid from "@/components/finance/FinanceGrid";
import QuoteMonthSummary from "@/components/brokerage/QuoteMonthSummary";
import TableCsvExportButton from "@/components/kpi/TableCsvExportButton";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import PublicQuotePage from "@/components/quotes/PublicQuotePage";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetFreightQuote, apiListFreightQuotes } from "@/lib/api";
import type { FreightQuoteDetail, FreightQuoteList } from "@/types/public-quotes";

const LEDGER_EXPORT_CLASS =
  "inline-flex items-center gap-1.5 rounded-[3px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs font-semibold text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:cursor-not-allowed disabled:opacity-50";

const FIELD_CLASS =
  "w-full rounded-lg border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-sm text-ledger-ink outline-none transition-colors focus:border-ledger-ink focus:ring-2 focus:ring-quick-yellow/40";

function currentMonthValue(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function formatIssued(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export default function TransportFreightQuotes({ embedded = false }: { embedded?: boolean }) {
  const { t, locale } = useTranslation();
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const [monthValue, setMonthValue] = useState(currentMonthValue);
  const [preparerEmail, setPreparerEmail] = useState("");
  const [serviceType, setServiceType] = useState("");
  const [list, setList] = useState<FreightQuoteList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [editing, setEditing] = useState<FreightQuoteDetail | null>(null);
  const [opening, setOpening] = useState(false);
  const [search, setSearch] = useState("");

  const [year, month] = monthValue.split("-").map((part) => Number(part));
  const monthLabel = useMemo(() => {
    if (!year || !month) return "";
    return new Intl.DateTimeFormat(locale === "es" ? "es" : "en", {
      month: "long",
      year: "numeric",
    }).format(new Date(year, month - 1, 1));
  }, [locale, month, year]);

  useEffect(() => {
    if (!authLoading && user?.userType === "client") {
      router.replace("/platform");
    }
  }, [authLoading, router, user]);

  useEffect(() => {
    if (!year || !month) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiListFreightQuotes({
      year,
      month,
      preparerEmail,
      serviceType,
    })
      .then((data) => {
        if (!cancelled) setList(data);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setList(null);
          setError(reason instanceof Error ? reason.message : t("brokerage.freightQuotes.loadError"));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [month, preparerEmail, refreshKey, serviceType, t, year]);

  const columns = useMemo(
    () => [
      t("brokerage.freightQuotes.columns.quote"),
      t("brokerage.freightQuotes.columns.subject"),
      t("brokerage.freightQuotes.columns.issued"),
      t("brokerage.freightQuotes.columns.user"),
      t("brokerage.freightQuotes.columns.company"),
      t("brokerage.freightQuotes.columns.line"),
      t("brokerage.freightQuotes.columns.pickup"),
      t("brokerage.freightQuotes.columns.delivery"),
      t("brokerage.freightQuotes.columns.equipment"),
      t("brokerage.freightQuotes.columns.cost"),
      t("brokerage.freightQuotes.columns.sale"),
      t("brokerage.freightQuotes.columns.status"),
    ],
    [t],
  );

  const visibleQuotes = useMemo(() => {
    const needle = search.trim().toLowerCase();
    const quotes = list?.quotes ?? [];
    if (!needle) return quotes;
    return quotes.filter((quote) =>
      [quote.quote_number, quote.email_subject, quote.client_company_name, quote.service_type].some((value) =>
        String(value || "")
          .toLowerCase()
          .includes(needle),
      ),
    );
  }, [list?.quotes, search]);

  const rows = useMemo(() => {
    return visibleQuotes.map((quote) => ({
      [columns[0]]: quote.quote_number,
      [columns[1]]: quote.email_subject || "",
      [columns[2]]: formatIssued(quote.issued_at),
      [columns[3]]: quote.preparer_email || "",
      [columns[4]]: quote.client_company_name,
      [columns[5]]: quote.service_type,
      [columns[6]]: quote.origin,
      [columns[7]]: quote.destination,
      [columns[8]]: quote.equipment_type,
      [columns[9]]: quote.cost_amount || "",
      [columns[10]]: quote.sale_amount || "",
      [columns[11]]: quote.quote_status || "",
    }));
  }, [columns, visibleQuotes]);

  async function openQuote(row: Record<string, unknown>) {
    const quoteNumber = String(row[columns[0]] ?? "");
    if (!quoteNumber || opening) return;
    setOpening(true);
    setError(null);
    try {
      const detail = await apiGetFreightQuote(quoteNumber);
      setEditing(detail);
      window.requestAnimationFrame(() => {
        document.getElementById("transport-quote-form")?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : t("brokerage.freightQuotes.loadError"));
    } finally {
      setOpening(false);
    }
  }

  if (!authLoading && user?.userType === "client") return null;

  return (
    <div className="w-full">
      {embedded ? null : (
        <ModulePageHeader
          kicker={t("sidebar.brokerage")}
          title={t("brokerage.freightQuotes.title")}
          subtitle={t("brokerage.freightQuotes.subtitle")}
        />
      )}

      {list?.summary ? (
        <QuoteMonthSummary
          summary={list.summary}
          monthLabel={monthLabel}
          selectedService={serviceType}
          selectedPreparer={preparerEmail}
          onSelectService={setServiceType}
          onSelectPreparer={setPreparerEmail}
          t={t}
        />
      ) : loading ? (
        <div className="flex min-h-24 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      ) : null}

      <section className="rounded-xl border border-ledger-rule bg-ledger-surface p-4 sm:p-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid min-w-0 flex-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <label className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
            {t("brokerage.freightQuotes.month")}
            <input
              type="month"
              value={monthValue}
              className={`${FIELD_CLASS} mt-1.5`}
              onChange={(event) => setMonthValue(event.target.value)}
            />
          </label>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
            {t("brokerage.freightQuotes.user")}
            <select
              value={preparerEmail}
              className={`${FIELD_CLASS} mt-1.5`}
              onChange={(event) => setPreparerEmail(event.target.value)}
            >
              <option value="">{t("brokerage.freightQuotes.allUsers")}</option>
              {(list?.preparers ?? []).map((email) => (
                <option key={email} value={email}>
                  {email}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
            {t("brokerage.freightQuotes.businessLine")}
            <select
              value={serviceType}
              className={`${FIELD_CLASS} mt-1.5`}
              onChange={(event) => setServiceType(event.target.value)}
            >
              <option value="">{t("brokerage.freightQuotes.allLines")}</option>
              {(list?.services ?? ["FTL", "LTL", "Local", "Drayage"]).map((service) => (
                <option key={service} value={service}>
                  {service}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-2">
            {t("brokerage.freightQuotes.search")}
            <input
              type="search"
              value={search}
              placeholder={t("brokerage.freightQuotes.searchPlaceholder")}
              className={`${FIELD_CLASS} mt-1.5`}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </div>
          <TableCsvExportButton
            rows={rows}
            columns={columns}
            totalRows={rows.length}
            downloadFilename={`quote-list-${year}-${String(month).padStart(2, "0")}.csv`}
            className={`${LEDGER_EXPORT_CLASS} mb-0.5`}
          />
        </div>

        {error ? (
          <p className="mt-4 rounded-lg border border-ledger-neg bg-ledger-neg-bg px-4 py-3 text-sm text-ledger-neg" role="alert">
            {error}
          </p>
        ) : null}

        <div className={`quote-list-grid mt-2 ${opening ? "cursor-wait" : "cursor-pointer"}`}>
          {loading && !list ? (
            <div className="flex min-h-24 items-center justify-center">
              <div className="h-8 w-8 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
            </div>
          ) : (
            <FinanceGrid rows={rows} columns={columns} emptyLabel={t("brokerage.freightQuotes.empty")} onRowClicked={(row) => void openQuote(row)} />
          )}
        </div>
      </section>

      {editing ? (
        <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4" role="dialog" aria-modal="true" aria-labelledby="quote-edit-title">
          <div className="my-6 w-full max-w-5xl rounded-xl bg-ledger-paper p-4 shadow-2xl sm:p-6">
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-ink-3">
                  {t("brokerage.freightQuotes.editTitle")}
                </p>
                <h2 id="quote-edit-title" className="font-serif text-2xl text-ledger-ink">
                  {editing.quote_number}
                </h2>
                {editing.edited_at ? (
                  <p className="mt-1 text-xs text-ledger-ink-2">
                    {t("brokerage.freightQuotes.lastEdit")} {formatIssued(editing.edited_at)}
                    {editing.edited_by ? ` · ${editing.edited_by}` : ""}
                  </p>
                ) : null}
              </div>
              <button
                type="button"
                className="rounded-md border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm font-semibold text-ledger-ink"
                onClick={() => setEditing(null)}
              >
                {t("brokerage.freightQuotes.close")}
              </button>
            </div>
            <PublicQuotePage
              key={editing.quote_number}
              variant="platform"
              layout="sheet"
              editing={editing}
              onSaved={() => {
                setEditing(null);
                setRefreshKey((value) => value + 1);
              }}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
