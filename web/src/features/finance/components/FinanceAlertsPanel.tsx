"use client";

import { Fragment, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, ChevronDown, MapPin } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { StatusBadge } from "@/shared/ui/status-badge";
import type { FinanceFilterState, FinanceTableKey, FinanceTablePage } from "@/types/finance";
import { LazyFinanceTable } from "@/features/finance/components/LazyFinanceTable";

const CUSTOMERS_PATH = "/platform/finances/settings/customers";
const QUICKBOOKS_URL = "https://qbo.intuit.com/app/homepage";

type AlertTone = "neg" | "y";

type AlertDef = {
  table: FinanceTableKey;
  totalRows: number;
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

function fill(template: string, values: Record<string, ReactNode>): ReactNode {
  return template.split(/(\{\w+\})/g).map((part, index) => {
    const match = /^\{(\w+)\}$/.exec(part);
    return <Fragment key={index}>{match ? values[match[1]] : part}</Fragment>;
  });
}

const actionClass = `inline-flex h-8 items-center gap-1.5 rounded-lg bg-cabina-y px-3 text-[13px] font-semibold text-cabina-on-y shadow-primary ${cabinaFocus}`;

export function FinanceAlertsPanel({
  pendingReviewRows,
  missingBdmRows,
  negativeIncomeRows,
  filters,
  fetchPage,
}: FinanceAlertsPanelProps) {
  const { t } = useTranslation();
  const [openTable, setOpenTable] = useState<FinanceTableKey | null>(null);
  const strong = (text: string) => <strong className="font-semibold text-cabina-t1">{text}</strong>;

  useEffect(() => {
    if (!openTable) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenTable(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openTable]);

  const alerts: AlertDef[] = [
    {
      table: "pending_review",
      totalRows: pendingReviewRows,
      tableTitle: t("finance.board.pendingTable"),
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
      tableTitle: t("finance.board.missingBdmTable"),
      title: t("finance.alerts.missingBdmTitle"),
      description: t("finance.alerts.missingBdmDesc"),
      where: fill(t("finance.alerts.missingBdmWhere"), {
        place: strong(t("finance.alerts.customersPlace")),
        field: strong("Assigned BDM"),
      }),
      tone: "y",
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

  const visible = alerts.filter((alert) => alert.totalRows > 0);
  if (visible.length === 0) return null;
  const openAlert = visible.find((alert) => alert.table === openTable);

  return (
    <div>
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        {visible.map((alert) => {
          const expanded = openTable === alert.table;
          const panelId = `finance-alert-table-${alert.table}`;
          return (
            <article key={alert.table} className="flex flex-col gap-3 rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
              <div className="flex items-start gap-3">
                <StatusBadge label={String(alert.totalRows)} tone={alert.tone} />
                <div>
                  <h3 className="text-[14.5px] font-semibold leading-snug text-cabina-t1">{alert.title}</h3>
                  <p className="mt-0.5 text-[13px] text-cabina-t2">{alert.description}</p>
                </div>
              </div>
              <p className="flex items-start gap-2 rounded-lg border border-cabina-b1 bg-cabina-s2 px-2.5 py-2 text-[12.5px] text-cabina-t2">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                <span>{alert.where}</span>
              </p>
              <div className="mt-auto flex flex-wrap items-center gap-3">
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
                  className={`inline-flex h-8 items-center gap-1 text-[13px] font-semibold text-cabina-t1 underline decoration-cabina-b2 underline-offset-[3px] ${cabinaFocus}`}
                >
                  {expanded ? t("finance.alerts.hideTable") : alert.viewLabel}
                  <ChevronDown className={`h-3.5 w-3.5 transition-transform ${expanded ? "rotate-180" : ""}`} aria-hidden />
                </button>
              </div>
            </article>
          );
        })}
      </div>
      {openAlert ? (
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
      ) : null}
    </div>
  );
}
