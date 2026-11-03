import { LEDGER_COLORS } from "@/components/kpi/charts/theme";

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
  ink: LEDGER_COLORS.ink,
  ink2: LEDGER_COLORS.ink2,
  ink3: LEDGER_COLORS.ink3,
  yellow: LEDGER_COLORS.midBar,
  gold: "#B8860B",
  neg: LEDGER_COLORS.neg,
  pos: LEDGER_COLORS.pos,
  rule: LEDGER_COLORS.ruleSoft,
  priority: {
    "Priority Urgent": LEDGER_COLORS.neg,
    "Priority 1": "#E06A3B",
    "Priority 2": "#D9A800",
    "Priority 3": LEDGER_COLORS.pos,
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
    return <div style={{ height }} className="border-b border-dashed border-ledger-rule" aria-hidden />;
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
    <div className="mb-4 mt-8 flex flex-wrap items-end justify-between gap-2 border-t-2 border-ledger-ink pt-3 first:mt-2">
      <h2 className="font-serif text-[20px] font-normal text-ledger-ink">{title}</h2>
      {subtitle ? <p className="max-w-xl text-[11.5px] text-ledger-ink-3">{subtitle}</p> : null}
    </div>
  );
}

/** Open-pipeline stages. Black, copper, corporate yellow, green — far enough apart to read the majority. */
export const OPEN_STAGE_COLORS = {
  unprocessed: "#1C1B19",
  picking: "#C98A5A",
  picked: "#FDD402",
  packed: "#1F6F4A",
} as const;

export const HOUR_SERIES_COLORS = {
  created: "#1C1B19",
  picked: "#C98A5A",
  packed: "#FDD402",
  despatched: "#1F6F4A",
} as const;

export const panelClass = "min-w-0 rounded-[8px] border border-ledger-rule bg-ledger-surface";

/** Email logins show only the name before @. */
export function displayPickerName(user: string): string {
  const at = user.indexOf("@");
  if (at > 0) return user.slice(0, at);
  return user;
}
