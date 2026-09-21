"use client";

import { Database, RefreshCw } from "lucide-react";
import { MONTHS, yearOptions } from "@/lib/kpiFormat";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { formatRelativeTime } from "@/lib/formatRelativeTime";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { KpiFilterState, KpiMeta } from "@/types/kpi";

type KpiFiltersProps = {
  filters: KpiFilterState;
  meta: KpiMeta | undefined;
  onChange: (next: Partial<KpiFilterState>) => void;
  onRefresh: () => void;
  loading?: boolean;
  showDataSourceBadge?: boolean;
  updatedAt?: number | null;
};

export default function KpiFiltersBar({
  filters,
  meta,
  onChange,
  onRefresh,
  loading,
  showDataSourceBadge = false,
  updatedAt,
}: KpiFiltersProps) {
  const { t, locale } = useTranslation();
  const clients = meta?.clients ?? ["All"];
  const singleClient = clients.length === 1;
  const lastSyncLabel = formatLastSyncDateTime(meta?.lastSync?.finishedAt, locale);

  return (
    <div className="glass-card mb-6 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">Filters</h2>
          {showDataSourceBadge && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300">
              <Database className="h-3 w-3" />
              PostgreSQL
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          {lastSyncLabel ? (
            <span className="text-[10px] tabular-nums text-quick-gray-light">
              {t("kpi.lastSync")}: {lastSyncLabel}
            </span>
          ) : null}
          {updatedAt != null && (
            <span className="text-[10px] tabular-nums text-quick-gray-light">
              Updated {formatRelativeTime(updatedAt)}
            </span>
          )}
          <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-1.5 text-xs font-medium text-quick-gray-light transition hover:border-quick-yellow/30 hover:text-white disabled:opacity-50"
          title="Refresh data"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <FilterSelect label="Year" value={filters.year} options={yearOptions()} onChange={(v) => onChange({ year: v })} />
        <FilterSelect label="Month" value={filters.month} options={[...MONTHS]} onChange={(v) => onChange({ month: v })} />

        <div>
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
            Client
          </label>
          {singleClient ? (
            <input
              type="text"
              value={clients[0]}
              disabled
              className="w-full rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-white"
            />
          ) : (
            <select
              value={filters.client}
              onChange={(e) => onChange({ client: e.target.value })}
              className="w-full rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-white"
            >
              {clients.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>
    </div>
  );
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
