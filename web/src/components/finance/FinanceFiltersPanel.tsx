"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceMeta, FinancePeriod } from "@/types/finance";

type FinanceFiltersProps = {
  meta: FinanceMeta | null | undefined;
  year: number;
  month: number;
  businessLine: string;
  onChange: (next: { year?: number; month?: number; businessLine?: string }) => void;
  onRefresh: () => void;
  loading?: boolean;
  updatedAt?: number | null;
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
}: FinanceFiltersProps) {
  const { t } = useTranslation();
  const periods = meta?.periods ?? [];
  const periodKey = `${year}-${month}`;
  const businessLines = meta?.businessLines ?? ["All"];

  const handlePeriodChange = (label: string) => {
    const match = periods.find((p) => p.label === label);
    if (match) onChange({ year: match.year, month: match.month });
  };

  const currentLabel =
    periods.find((p) => p.year === year && p.month === month)?.label ??
    `${month}/${year}`;

  return (
    <div className="glass-card mb-6 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
          {t("finance.filters")}
        </h2>
        <div className="flex items-center gap-3">
          {updatedAt != null && (
            <span className="text-[10px] tabular-nums text-quick-gray-light">
              Updated {formatRelative(updatedAt)}
            </span>
          )}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-1.5 text-xs font-medium text-quick-gray-light transition hover:border-quick-yellow/30 hover:text-white disabled:opacity-50"
          >
            Refresh
          </button>
        </div>
      </div>

      {meta?.dataStatus && (
        <p className="mb-3 text-xs text-quick-gray-light">{meta.dataStatus}</p>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FilterSelect
          label={t("finance.analysisMonth")}
          value={currentLabel}
          options={periods.map((p) => p.label)}
          onChange={handlePeriodChange}
        />
        <FilterSelect
          label={t("finance.businessLine")}
          value={businessLine}
          options={businessLines}
          onChange={(v) => onChange({ businessLine: v })}
        />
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
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-white"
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
