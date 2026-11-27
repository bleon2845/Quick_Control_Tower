"use client";

import { Calendar, Database, Filter, RefreshCw } from "lucide-react";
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
  const singleClient = clients.length === 1 && clients[0] !== "All";
  const lastSyncLabel = formatLastSyncDateTime(meta?.lastSync?.finishedAt, locale);

  return (
    <div className="mb-6 border-b border-cabina-b1 border-t-[2px] border-t-cabina-t1 py-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 className="inline-flex items-center gap-2 text-sm font-semibold tracking-wide text-cabina-t1">
            <Filter className="h-4 w-4" strokeWidth={1.75} aria-hidden />
            Filters
          </h2>
          {showDataSourceBadge && (
            <span className="inline-flex items-center gap-1.5 rounded-[4px] bg-cabina-pos/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-cabina-pos">
              <Database className="h-3 w-3" strokeWidth={1.75} />
              PostgreSQL
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          {lastSyncLabel ? (
            <span className="text-[10px] tabular-nums text-cabina-t3">
              {t("kpi.lastSync")}: {lastSyncLabel}
            </span>
          ) : null}
          {updatedAt != null && (
            <span className="text-[10px] tabular-nums text-cabina-t3">
              Updated {formatRelativeTime(updatedAt)}
            </span>
          )}
          <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-medium text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1 disabled:opacity-50"
          title="Refresh data"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} strokeWidth={1.75} />
          Refresh
        </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <FilterSelect icon={Calendar} label="Year" value={filters.year} options={yearOptions()} onChange={(v) => onChange({ year: v })} />
        <FilterSelect icon={Calendar} label="Month" value={filters.month} options={[...MONTHS]} onChange={(v) => onChange({ month: v })} />

        <div>
          <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
            <Filter className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
            Client
          </label>
          {singleClient ? (
            <input
              type="text"
              value={clients[0]}
              disabled
              className="w-full rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-sm text-cabina-t1"
            />
          ) : (
            <select
              value={filters.client}
              onChange={(e) => onChange({ client: e.target.value })}
              className="w-full rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-sm text-cabina-t1"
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
  icon: Icon,
  label,
  value,
  options,
  onChange,
}: {
  icon?: typeof Calendar;
  label: string;
  value: string;
  options: string[];
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
        {Icon ? <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden /> : null}
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-2 text-sm text-cabina-t1"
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
