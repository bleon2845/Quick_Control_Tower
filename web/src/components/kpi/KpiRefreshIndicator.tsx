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
      className="mb-4 flex items-center gap-3 rounded-[3px] border px-4 py-2.5"
      style={{
        borderColor: "var(--refresh-indicator-border, rgba(255, 255, 255, 0.1))",
        background: "var(--refresh-indicator-bg, rgba(10, 10, 10, 0.4))",
      }}
      role="status"
      aria-live="polite"
    >
      <div
        className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-t-transparent"
        style={{
          borderColor: "var(--refresh-indicator-track, rgba(253, 212, 2, 0.3))",
          borderTopColor: "var(--refresh-indicator-accent, #FDD402)",
        }}
      />
      <div className="min-w-0 flex-1">
        <p
          className="text-xs font-medium"
          style={{ color: "var(--refresh-indicator-text, #888888)" }}
        >
          {label}
        </p>
        <div
          className="mt-1.5 h-1.5 overflow-hidden rounded-full"
          style={{ background: "var(--refresh-indicator-track, rgba(255, 255, 255, 0.1))" }}
        >
          <div
            className="h-full rounded-full transition-all duration-500 ease-out"
            style={{
              width: `${progress}%`,
              background: "var(--refresh-indicator-accent, #FDD402)",
            }}
          />
        </div>
      </div>
      <span
        className="shrink-0 text-[10px] font-semibold tabular-nums"
        style={{ color: "var(--refresh-indicator-accent, #FDD402)" }}
      >
        {progress}%
      </span>
    </div>
  );
}
