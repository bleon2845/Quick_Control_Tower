"use client";

import { useId } from "react";
import { ArrowDown, ArrowUp, type LucideIcon } from "lucide-react";
import { STATUS_CLASSES, STATUS_EDGE_COLOR, type FinanceStatus } from "@/lib/financeStatus";

type WarehouseBillingKpiCardProps = {
  title: string;
  value: string;
  subtitle: string;
  deltaPct?: number | null;
  deltaHint?: string;
  icon: LucideIcon;
  trend: number[];
};

function trendIsUp(values: number[]): boolean | null {
  if (values.length < 2) return null;
  const first = values[0] ?? 0;
  const last = values[values.length - 1] ?? 0;
  if (last === first) return null;
  return last > first;
}

function deltaStatus(deltaPct: number | null | undefined): FinanceStatus {
  if (deltaPct == null) return "neutral";
  return deltaPct >= 0 ? "pos" : "neg";
}

const SPARK_COLOR: Record<"pos" | "neg" | "neutral", string> = {
  pos: "#1F6F4A",
  neg: "#A8332B",
  neutral: "#A9A498",
};

function Sparkline({ values, tone }: { values: number[]; tone: "pos" | "neg" | "neutral" }) {
  const gradId = useId().replace(/:/g, "");
  const color = SPARK_COLOR[tone];
  const width = 168;
  const height = 72;
  const padX = 4;
  const padY = 8;
  const series = values.length ? values : [0, 0];
  const min = Math.min(...series);
  const max = Math.max(...series);
  const span = max - min || 1;
  const last = Math.max(series.length - 1, 1);
  const points = series.map((value, index) => {
    const x = padX + (index / last) * (width - padX * 2);
    const y = height - padY - ((value - min) / span) * (height - padY * 2);
    return [x, y] as const;
  });
  const line = points.map(([x, y]) => `${x},${y}`).join(" ");
  const area = `${padX},${height - padY} ${line} ${width - padX},${height - padY}`;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="h-16 w-full max-w-[10.5rem] shrink-0"
      aria-hidden
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.12" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={area} fill={`url(#${gradId})`} />
      <polyline
        points={line}
        fill="none"
        stroke={color}
        strokeWidth="2.25"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function WarehouseBillingKpiCard({
  title,
  value,
  subtitle,
  deltaPct,
  deltaHint = "",
  icon: Icon,
  trend,
}: WarehouseBillingKpiCardProps) {
  const up = trendIsUp(trend);
  const sparkTone: "pos" | "neg" | "neutral" = up == null ? "neutral" : up ? "pos" : "neg";
  const status = deltaStatus(deltaPct);
  const styles = STATUS_CLASSES[status];

  return (
    <div
      className="relative w-full min-w-0 overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface px-3.5 py-3.5 shadow-[0_1px_2px_rgba(28,27,25,0.05)]"
      style={{ borderLeftWidth: 3, borderLeftColor: STATUS_EDGE_COLOR[status] }}
    >
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex min-w-0 items-center gap-2">
            <span
              className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] ${styles.chip}`}
            >
              <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
            </span>
            <p className="truncate text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
              {title}
            </p>
          </div>
          <p className="mt-2 font-sans text-[25px] font-semibold leading-none tracking-[-0.4px] text-ledger-ink tabular-nums">
            {value}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[11.5px] leading-snug text-ledger-ink-2">
            {deltaPct == null || deltaPct === undefined ? (
              <span className="font-semibold text-ledger-ink-3">—</span>
            ) : (
              <span
                className={`inline-flex items-center gap-0.5 rounded-[4px] px-1.5 py-0.5 text-[11px] font-semibold ${styles.badge}`}
              >
                {deltaPct >= 0 ? (
                  <ArrowUp className="h-3 w-3" strokeWidth={1.75} aria-hidden />
                ) : (
                  <ArrowDown className="h-3 w-3" strokeWidth={1.75} aria-hidden />
                )}
                {`${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%${deltaHint ? ` ${deltaHint}` : ""}`}
              </span>
            )}
            {subtitle ? (
              <>
                <span aria-hidden>·</span>
                <span>{subtitle}</span>
              </>
            ) : null}
          </div>
        </div>
        <Sparkline values={trend} tone={sparkTone} />
      </div>
    </div>
  );
}
