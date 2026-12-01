import { SectionTitle } from "@/shared/ui/section-title";

/** Replace `{name}` placeholders in a translated string. */
export function fmt(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in vars ? String(vars[key]) : match,
  );
}

/** Decimal hours → compact duration (48m, 1h 52m, 2d 4h). */
export function formatHours(hours: number | null | undefined): string {
  if (hours == null || !Number.isFinite(hours)) return "—";
  const totalMinutes = Math.max(Math.round(hours * 60), 0);
  if (totalMinutes < 60) return `${totalMinutes}m`;
  const days = Math.floor(totalMinutes / 1440);
  const h = Math.floor((totalMinutes % 1440) / 60);
  const m = totalMinutes % 60;
  if (days > 0) return `${days}d ${h}h`;
  return m ? `${h}h ${m.toString().padStart(2, "0")}m` : `${h}h`;
}

export function formatMinutes(minutes: number | null | undefined): string {
  if (minutes == null) return "—";
  return formatHours(minutes / 60);
}

export const HOURLY_COLORS = {
  ink: "var(--t1)",
  ink2: "var(--t2)",
  ink3: "var(--t2)",
  yellow: "var(--y)",
  gold: "var(--y-ink)",
  neg: "var(--neg)",
  pos: "var(--pos)",
  warn: "var(--warn)",
  rule: "var(--b1)",
  priority: {
    "Priority Urgent": "var(--neg)",
    "Priority 1": "var(--warn)",
    "Priority 2": "var(--y-ink)",
    "Priority 3": "var(--pos)",
  } as Record<string, string>,
};

type SparklineProps = {
  values: number[];
  color: string;
  height?: number;
  ariaLabel?: string;
};

/** Small area sparkline; the last point is the current value. */
export function Sparkline({ values, color, height = 34, ariaLabel }: SparklineProps) {
  if (values.length < 2) {
    return <div style={{ height }} className="border-b border-dashed border-cabina-b1" aria-hidden />;
  }
  const width = 120;
  const max = Math.max(...values, 1);
  const points = values.map((value, index) => [
    2 + (index * (width - 4)) / (values.length - 1),
    height - 4 - ((height - 8) * value) / max,
  ]);
  const line = points.map((point) => point.join(",")).join(" ");
  const last = points[points.length - 1];
  const area = `M${points[0][0]},${height - 2} L${points.map((p) => p.join(",")).join(" L")} L${last[0]},${height - 2} Z`;
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      height={height}
      preserveAspectRatio="none"
      role={ariaLabel ? "img" : undefined}
      aria-label={ariaLabel}
      aria-hidden={ariaLabel ? undefined : true}
    >
      <path d={area} fill={color} opacity={0.12} />
      <polyline points={line} fill="none" stroke={color} strokeWidth={1.8} vectorEffect="non-scaling-stroke" />
      <circle cx={last[0]} cy={last[1]} r={2.6} fill={color} />
    </svg>
  );
}

export function SectionHeading({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mt-8 first:mt-2">
      <SectionTitle title={title} />
      {subtitle ? <p className="-mt-1 mb-3 max-w-3xl text-[13px] text-cabina-t2">{subtitle}</p> : null}
    </div>
  );
}

export const OPEN_STAGE_COLORS = {
  unprocessed: "var(--t1)",
  picking: "var(--warn)",
  picked: "var(--y)",
  packed: "var(--pos)",
} as const;

export const HOUR_SERIES_COLORS = {
  created: "var(--t1)",
  picked: "var(--warn)",
  packed: "var(--y)",
  despatched: "var(--pos)",
} as const;

export const panelClass = "min-w-0 rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card";

/** Email logins show only the name before @. */
export function displayPickerName(user: string): string {
  const at = user.indexOf("@");
  if (at > 0) return user.slice(0, at);
  return user;
}
