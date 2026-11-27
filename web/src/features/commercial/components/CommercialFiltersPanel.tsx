"use client";

import { Filter, RefreshCw } from "lucide-react";
import type { CommercialFilterState, CommercialMeta } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  displayCommercialDayOption,
  displayCommercialMonthOption,
  displayCommercialYearOption,
} from "@/lib/commercialFilterLabels";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

type Props = {
  meta: CommercialMeta | null | undefined;
  filters: CommercialFilterState;
  onChange: (next: Partial<CommercialFilterState>) => void;
  onRefresh: () => void;
  loading?: boolean;
};

export default function CommercialFiltersPanel({
  meta,
  filters,
  onChange,
  onRefresh,
  loading,
}: Props) {
  const { t, locale } = useTranslation();
  const lastSyncLabel = formatLastSyncDateTime(meta?.lastSync?.finishedAt, locale);
  const allLabel = t("commercial.allOption");
  const years = meta?.years ?? ["Todos"];
  const months = meta?.months ?? ["Todos"];
  const days = meta?.days ?? ["Todos"];
  const probabilityOptions = meta?.probabilityOptions ?? ["Todos"];

  const applyCalendar = (patch: { year?: string; month?: string; day?: string }) => {
    onChange({
      open: { ...filters.open, ...patch },
      closed: { ...filters.closed, ...patch },
    });
  };

  return (
    <div className="mb-6 border-b border-ledger-rule border-t-[2px] border-t-ledger-ink py-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="inline-flex items-center gap-2 text-sm font-semibold tracking-wide text-ledger-ink">
          <Filter className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          {t("commercial.filters")}
        </h2>
        <div className="flex items-center gap-3">
          {meta?.dataStatus?.message && meta.dataStatus.message !== "OK" && (
            <p className="text-xs text-ledger-ink-2">{meta.dataStatus.message}</p>
          )}
          {lastSyncLabel ? (
            <span className="text-[10px] tabular-nums text-ledger-ink-2">
              {t("commercial.lastSync")}: {lastSyncLabel}
            </span>
          ) : null}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-1.5 text-xs font-medium text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:opacity-50"
            title={t("commercial.refresh")}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} strokeWidth={1.75} />
            {t("commercial.refresh")}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <FilterSelect
          label={t("commercial.year")}
          value={filters.open.year}
          options={years}
          formatOption={(value) => displayCommercialYearOption(value, locale, allLabel)}
          onChange={(v) => applyCalendar({ year: v })}
        />
        <FilterSelect
          label={t("commercial.month")}
          value={filters.open.month}
          options={months}
          formatOption={(value) => displayCommercialMonthOption(value, locale, allLabel)}
          onChange={(v) => applyCalendar({ month: v })}
        />
        <FilterSelect
          label={t("commercial.day")}
          value={filters.open.day}
          options={days}
          formatOption={(value) => displayCommercialDayOption(value, locale, allLabel)}
          onChange={(v) => applyCalendar({ day: v })}
        />
        <FilterSelect
          label={t("commercial.probability")}
          value={filters.open.probability ?? "Todos"}
          options={probabilityOptions}
          formatOption={(value) =>
            value === "Todos" || value.toLowerCase() === "all" ? allLabel : `${value}%`
          }
          onChange={(v) => onChange({ open: { ...filters.open, probability: v } })}
        />
      </div>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  options,
  formatOption,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  formatOption: (value: string) => string;
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm text-ledger-ink"
      >
        {options.map((o) => (
          <option key={o} value={o}>
            {formatOption(o)}
          </option>
        ))}
      </select>
    </div>
  );
}
