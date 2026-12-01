"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import {
  TRANSPORT_SERVICE_MODES,
  type BrokerageFilterState,
  type BrokerageMeta,
  type BrokerageMode,
} from "@/types/brokerage";

type BrokerageFiltersPanelProps = {
  meta: BrokerageMeta | null | undefined;
  filters: BrokerageFilterState;
  onChange: (next: Partial<BrokerageFilterState>) => void;
  transitStatuses?: Array<{ status: string; count: number }>;
};

const MONTH_OPTIONS = [
  { value: 1, label: "January" },
  { value: 2, label: "February" },
  { value: 3, label: "March" },
  { value: 4, label: "April" },
  { value: 5, label: "May" },
  { value: 6, label: "June" },
  { value: 7, label: "July" },
  { value: 8, label: "August" },
  { value: 9, label: "September" },
  { value: 10, label: "October" },
  { value: 11, label: "November" },
  { value: 12, label: "December" },
] as const;

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: Array<{ value: string; label: string }>;
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 py-2 text-sm text-cabina-t1"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export default function BrokerageFiltersPanel({
  meta,
  filters,
  onChange,
  transitStatuses = [],
}: BrokerageFiltersPanelProps) {
  const { t, locale } = useTranslation();

  const modeLines = Array.from(new Set([...TRANSPORT_SERVICE_MODES, ...(meta?.lineas ?? [])]));
  const modeOptions: Array<{ value: string; label: string }> = [
    { value: "ALL", label: t("brokerage.filters.allModes") },
    ...modeLines.map((line) => ({
      value: line,
      label: line === "LTL" || line === "FTL" ? line : line.charAt(0) + line.slice(1).toLowerCase(),
    })),
  ];

  const comercialOptions = [
    { value: "ALL", label: t("brokerage.filters.allComerciales") },
    ...(meta?.comerciales ?? []).map((c) => ({ value: c, label: c })),
  ];

  const clientOptions = [
    { value: "ALL", label: t("brokerage.filters.allClients") },
    ...(meta?.clientes ?? []).map((c) => ({ value: c, label: c })),
  ];

  const bdmOptions = [
    { value: "ALL", label: t("brokerage.filters.allBdms") },
    ...(meta?.bdms ?? []).map((c) => ({ value: c, label: c })),
  ];

  const assignedBdmOptions = [
    { value: "ALL", label: t("brokerage.filters.allAssignedBdms") },
    ...(meta?.assignedBdms ?? []).map((c) => ({ value: c, label: c })),
  ];

  const statusOptions = [
    { value: "ALL", label: t("brokerage.filters.allStatuses") },
    ...transitStatuses.map((s) => ({
      value: s.status,
      label: `${s.status} (${s.count})`,
    })),
  ];

  const now = new Date();
  const yearOptions = Array.from(
    new Set([...(meta?.years ?? []), filters.year, now.getFullYear()].filter((y) => y > 0)),
  )
    .sort((a, b) => b - a)
    .map((y) => ({ value: String(y), label: String(y) }));

  const monthOptions = MONTH_OPTIONS.map((m) => ({
    value: String(m.value),
    label: m.label,
  }));

  const primusSync =
    formatLastSyncDateTime(meta?.quotesLastSync?.primus ?? null, locale) ?? "—";
  const quickAppSync =
    formatLastSyncDateTime(meta?.quotesLastSync?.quickApp ?? null, locale) ?? "—";

  return (
    <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card mb-6 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
          {t("brokerage.filtersTitle")}
        </h2>
        <div className="flex flex-wrap items-center gap-3 text-[10px] tabular-nums text-cabina-t2">
          <span>
            {t("brokerage.quotes.lastSyncPrimus")}: {primusSync}
          </span>
          <span>
            {t("brokerage.quotes.lastSyncQuickApp")}: {quickAppSync}
          </span>
        </div>
      </div>

      {meta?.rowCount != null && (
        <p className="mb-3 text-xs text-cabina-t2">
          {t("brokerage.meta.rows")}: {meta.rowCount.toLocaleString()}
        </p>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        <FilterSelect
          label={t("brokerage.filters.month")}
          value={String(filters.month)}
          options={monthOptions}
          onChange={(v) => onChange({ month: Number(v) })}
        />
        <FilterSelect
          label={t("brokerage.filters.year")}
          value={String(filters.year)}
          options={yearOptions}
          onChange={(v) => onChange({ year: Number(v) })}
        />
        <FilterSelect
          label={t("brokerage.filters.mode")}
          value={filters.mode}
          options={modeOptions}
          onChange={(v) => onChange({ mode: v as BrokerageMode })}
        />
        <FilterSelect
          label={t("brokerage.filters.comercial")}
          value={filters.comercial}
          options={comercialOptions}
          onChange={(v) => onChange({ comercial: v })}
        />
        <FilterSelect
          label={t("brokerage.filters.bdm")}
          value={filters.bdm}
          options={bdmOptions}
          onChange={(v) => onChange({ bdm: v })}
        />
        <FilterSelect
          label={t("brokerage.filters.assignedBdm")}
          value={filters.assignedBdm}
          options={assignedBdmOptions}
          onChange={(v) => onChange({ assignedBdm: v })}
        />
        <FilterSelect
          label={t("brokerage.filters.client")}
          value={filters.client}
          options={clientOptions}
          onChange={(v) => onChange({ client: v })}
        />
        <FilterSelect
          label={t("brokerage.filters.transitStatus")}
          value={filters.transitStatus}
          options={statusOptions}
          onChange={(v) => onChange({ transitStatus: v })}
        />
      </div>
    </div>
  );
}
