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
      className="mb-4 flex items-center gap-3 rounded-lg border border-white/10 bg-quick-black/40 px-4 py-2.5"
      role="status"
      aria-live="polite"
    >
      <div className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-quick-yellow/30 border-t-quick-yellow" />
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-quick-gray-light">{label}</p>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white/10">
          <div
            className="h-full rounded-full bg-gradient-to-r from-quick-yellow/80 to-quick-yellow transition-all duration-500 ease-out"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
      <span className="shrink-0 text-[10px] font-semibold tabular-nums text-quick-yellow">
        {progress}%
      </span>
    </div>
  );
}
