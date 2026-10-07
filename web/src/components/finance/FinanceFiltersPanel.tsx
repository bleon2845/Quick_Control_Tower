"use client";

import { Calendar, Filter, Layers, RefreshCw, User, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceMeta, FinancePeriod } from "@/types/finance";

type FinanceFiltersProps = {
  meta: FinanceMeta | null | undefined;
  year: number;
  month: number;
  businessLine: string;
  onChange: (next: {
    year?: number;
    month?: number;
    businessLine?: string;
    warehouseClient?: string;
  }) => void;
  onRefresh: () => void;
  loading?: boolean;
  updatedAt?: number | null;
  showBusinessLine?: boolean;
  client?: string;
  clientOptions?: string[];
  /** When set, replaces the finance QuickBooks / Primus / QuickApp banner. */
  statusText?: string;
};

export default function FinanceFiltersPanel({
  meta,
  year,
  month,
  businessLine,
  onChange,
  onRefresh,
  loading,
  updatedAt,
  showBusinessLine = true,
  client,
  clientOptions,
  statusText,
}: FinanceFiltersProps) {
  const { t } = useTranslation();
  const periods = meta?.periods ?? [];
  const businessLines = meta?.businessLines ?? ["All"];
  const status = statusText !== undefined ? statusText : meta?.dataStatus;

  const handlePeriodChange = (label: string) => {
    const match = periods.find((p) => p.label === label);
    if (match) onChange({ year: match.year, month: match.month });
  };

  const currentLabel =
    periods.find((p) => p.year === year && p.month === month)?.label ??
    `${month}/${year}`;

  return (
    <div className="mb-6 border-b border-ledger-rule border-t-[2px] border-t-ledger-ink py-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="inline-flex items-center gap-2 text-sm font-semibold tracking-wide text-ledger-ink">
          <Filter className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          {t("finance.filters")}
        </h2>
        <div className="flex items-center gap-3">
          {updatedAt != null && (
            <span className="text-[10px] tabular-nums text-ledger-ink-3">
              Updated {formatRelative(updatedAt)}
            </span>
          )}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-[3px] border border-ledger-rule px-3 py-1.5 text-xs font-medium text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} strokeWidth={1.75} />
            Refresh
          </button>
        </div>
      </div>

      {status ? (
        <p className="mb-3 text-[11.5px] text-ledger-ink-2">{status}</p>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FilterSelect
          icon={Calendar}
          label={t("finance.analysisMonth")}
          value={currentLabel}
          options={periods.map((p) => p.label)}
          onChange={handlePeriodChange}
        />
        {showBusinessLine ? (
          <FilterSelect
            icon={Layers}
            label={t("finance.businessLine")}
            value={businessLine}
            options={businessLines}
            onChange={(v) => onChange({ businessLine: v })}
          />
        ) : null}
        {clientOptions ? (
          <FilterSelect
            icon={User}
            label={t("finance.warehouseClientFilter")}
            value={client ?? "All"}
            options={clientOptions}
            onChange={(v) => onChange({ warehouseClient: v })}
          />
        ) : null}
      </div>
    </div>
  );
}

function formatRelative(ms: number): string {
  const diffMin = Math.floor((Date.now() - ms) / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin} min ago`;
  return `${Math.floor(diffMin / 60)} hr ago`;
}

function FilterSelect({
  icon: Icon,
  label,
  value,
  options,
  onChange,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
  options: string[];
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
        <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-[3px] border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm text-ledger-ink"
      >
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </div>
  );
}

export type { FinancePeriod };
