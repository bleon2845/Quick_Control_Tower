"use client";

import { Fragment, useState, type ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, ChevronDown, MapPin } from "lucide-react";
import LazyFinanceTable from "@/components/finance/LazyFinanceTable";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceFilterState, FinanceTableKey, FinanceTablePage } from "@/types/finance";

const CUSTOMERS_PATH = "/platform/finances/settings/customers";
const QUICKBOOKS_URL = "https://qbo.intuit.com/app/homepage";

type AlertTone = "neg" | "mid";

type AlertDef = {
  table: FinanceTableKey;
  totalRows: number;
  /** Title of the evidence table (kept as the current dashboard shows it). */
  tableTitle: string;
  title: string;
  description: string;
  where: ReactNode;
  tone: AlertTone;
  viewLabel: string;
  action: { label: string; href: string; external?: boolean };
};

type FinanceAlertsPanelProps = {
  pendingReviewRows: number;
  missingBdmRows: number;
  negativeIncomeRows: number;
  filters: FinanceFilterState;
  fetchPage: (
    filters: FinanceFilterState,
    table: FinanceTableKey,
    page: number,
    pageSize: number,
    signal: AbortSignal,
  ) => Promise<FinanceTablePage>;
};

const TONE_CLASS: Record<AlertTone, string> = {
  neg: "bg-ledger-neg-bg text-ledger-neg",
  mid: "bg-ledger-mid-bg text-ledger-mid",
};

/** Replaces `{name}` tokens in a translated string with React nodes. */
function fill(template: string, values: Record<string, ReactNode>): ReactNode {
  return template.split(/(\{\w+\})/g).map((part, i) => {
    const match = /^\{(\w+)\}$/.exec(part);
    return <Fragment key={i}>{match ? values[match[1]] : part}</Fragment>;
  });
}

export default function FinanceAlertsPanel({
  pendingReviewRows,
  missingBdmRows,
  negativeIncomeRows,
  filters,
  fetchPage,
}: FinanceAlertsPanelProps) {
  const { t } = useTranslation();
  const [openTable, setOpenTable] = useState<FinanceTableKey | null>(null);

  const strong = (text: string) => <strong className="font-semibold text-ledger-ink">{text}</strong>;

  const alerts: AlertDef[] = [
    {
      table: "pending_review",
      totalRows: pendingReviewRows,
      tableTitle: "Pending Review transactions",
      title: t("finance.alerts.pendingTitle"),
      description: t("finance.alerts.pendingDesc"),
      where: fill(t("finance.alerts.pendingWhere"), { place: strong("QuickBooks") }),
      tone: "neg",
      viewLabel: t("finance.alerts.viewTransactions").replace("{count}", String(pendingReviewRows)),
      action: { label: t("finance.alerts.openQuickBooks"), href: QUICKBOOKS_URL, external: true },
    },
    {
      table: "missing_bdm",
      totalRows: missingBdmRows,
      tableTitle: "Customers without BDM assignment",
      title: t("finance.alerts.missingBdmTitle"),
      description: t("finance.alerts.missingBdmDesc"),
      where: fill(t("finance.alerts.missingBdmWhere"), {
        place: strong(t("finance.alerts.customersPlace")),
        field: strong("Assigned BDM"),
      }),
      tone: "mid",
      viewLabel: t("finance.alerts.viewCustomers"),
      action: { label: t("finance.alerts.assignBdm"), href: CUSTOMERS_PATH },
    },
    {
      table: "negative_income",
      totalRows: negativeIncomeRows,
      tableTitle: t("finance.negativeIncomeTitle"),
      title: t("finance.alerts.negativeTitle"),
      description: t("finance.alerts.negativeDesc"),
      where: fill(t("finance.alerts.negativeWhere"), { place: strong("QuickBooks") }),
      tone: "neg",
      viewLabel: t("finance.alerts.viewTransactions").replace("{count}", String(negativeIncomeRows)),
      action: { label: t("finance.alerts.openQuickBooks"), href: QUICKBOOKS_URL, external: true },
    },
  ];

  const visible = alerts.filter((a) => a.totalRows > 0);
  if (visible.length === 0) return null;

  const openAlert = visible.find((a) => a.table === openTable);
  const gridCols =
    visible.length === 1 ? "lg:grid-cols-1" : visible.length === 2 ? "lg:grid-cols-2" : "lg:grid-cols-3";

  return (
    <section aria-labelledby="finance-alerts-title" className="mt-6">
      <div className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 id="finance-alerts-title" className="font-serif text-lg font-semibold text-ledger-ink">
          {t("finance.alerts.title")}
        </h3>
        <p className="text-[13px] text-ledger-ink-3">{t("finance.alerts.subtitle")}</p>
      </div>

      <div
        className={`grid grid-cols-1 overflow-hidden rounded-xl border border-ledger-rule bg-ledger-surface ${gridCols}`}
      >
        {visible.map((alert, i) => {
          const expanded = openTable === alert.table;
          const panelId = `finance-alert-table-${alert.table}`;
          const actionClass =
            "inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-quick-yellow px-3.5 text-[13px] font-semibold text-quick-black transition-colors hover:bg-quick-yellow-light";
          return (
            <article
              key={alert.table}
              className={`flex flex-col gap-3 p-5 ${
                i > 0 ? "border-t border-ledger-rule-soft lg:border-l lg:border-t-0" : ""
              }`}
            >
              <div className="flex items-start gap-3.5">
                <span
                  className={`grid h-[52px] min-w-[52px] shrink-0 place-items-center rounded-[10px] px-2 font-display text-[28px] font-bold leading-none ${TONE_CLASS[alert.tone]}`}
                >
                  {alert.totalRows}
                </span>
                <div>
                  <h4 className="text-[14.5px] font-semibold leading-snug text-ledger-ink">{alert.title}</h4>
                  <p className="mt-0.5 text-[13px] text-ledger-ink-2">{alert.description}</p>
                </div>
              </div>

              <p className="flex items-start gap-2 rounded-lg border border-ledger-rule-soft bg-ledger-paper px-2.5 py-2 text-[12.5px] text-ledger-ink-2">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ledger-ink-3" aria-hidden />
                <span>{alert.where}</span>
              </p>

              <div className="mt-auto flex flex-wrap items-center gap-4 pt-1">
                {alert.action.external ? (
                  <a href={alert.action.href} target="_blank" rel="noopener noreferrer" className={actionClass}>
                    {alert.action.label}
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
                  </a>
                ) : (
                  <Link href={alert.action.href} className={actionClass}>
                    {alert.action.label}
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
                  </Link>
                )}
                <button
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={panelId}
                  onClick={() => setOpenTable(expanded ? null : alert.table)}
                  className="inline-flex min-h-9 items-center gap-1.5 text-[13px] font-semibold text-ledger-ink underline decoration-ledger-rule underline-offset-[3px] hover:decoration-ledger-ink"
                >
                  {expanded ? t("finance.alerts.hideTable") : alert.viewLabel}
                  <ChevronDown
                    className={`h-3.5 w-3.5 transition-transform ${expanded ? "rotate-180" : ""}`}
                    aria-hidden
                  />
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {openAlert && (
        <div id={`finance-alert-table-${openAlert.table}`} className="mt-3">
          <LazyFinanceTable
            key={openAlert.table}
            title={openAlert.tableTitle}
            totalRows={openAlert.totalRows}
            filters={filters}
            table={openAlert.table}
            fetchPage={fetchPage}
            fixed
          />
        </div>
      )}
    </section>
  );
}
