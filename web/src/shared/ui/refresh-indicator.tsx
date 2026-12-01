type RefreshPhase = "idle" | "summary" | "charts" | "tables_meta" | "done";

type RefreshIndicatorProps = {
  phase?: RefreshPhase;
  label?: string;
};

const PHASE_PROGRESS: Record<string, number> = {
  summary: 35,
  charts: 70,
  tables_meta: 90,
  done: 100,
};

export function RefreshIndicator({ phase = "summary", label = "Updating dashboard…" }: RefreshIndicatorProps) {
  const progress = PHASE_PROGRESS[phase] ?? 25;

  return (
    <div
      className="mb-4 flex items-center gap-3 rounded-md border border-cabina-b1 bg-cabina-s2 px-4 py-2.5"
      role="status"
      aria-live="polite"
    >
      <div className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-cabina-b1 border-t-cabina-t1" />
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-cabina-t2">{label}</p>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-cabina-s3">
          <div className="h-full rounded-full bg-cabina-t1 transition-all duration-500 ease-out" style={{ width: `${progress}%` }} />
        </div>
      </div>
      <span className="shrink-0 text-[10px] font-semibold tabular-nums text-cabina-t1">{progress}%</span>
    </div>
  );
}
