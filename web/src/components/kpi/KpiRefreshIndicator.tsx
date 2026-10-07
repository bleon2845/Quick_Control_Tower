"use client";

type KpiRefreshIndicatorProps = {
  phase?: "idle" | "summary" | "charts" | "tables_meta" | "done";
  label?: string;
};

const PHASE_PROGRESS: Record<string, number> = {
  summary: 35,
  charts: 70,
  tables_meta: 90,
  done: 100,
};

export default function KpiRefreshIndicator({
  phase = "summary",
  label = "Updating dashboard…",
}: KpiRefreshIndicatorProps) {
  const progress = PHASE_PROGRESS[phase] ?? 25;

  return (
    <div
      className="mb-4 flex items-center gap-3 rounded-[6px] border border-ledger-rule bg-ledger-neutral-bg px-4 py-2.5"
      role="status"
      aria-live="polite"
    >
      <div className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-ledger-rule-soft border-t-ledger-ink" />
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-ledger-ink-2">
          {label}
        </p>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-ledger-rule-soft">
          <div
            className="h-full rounded-full bg-ledger-ink transition-all duration-500 ease-out"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
      <span className="shrink-0 text-[10px] font-semibold tabular-nums text-ledger-ink">
        {progress}%
      </span>
    </div>
  );
}
