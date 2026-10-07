"use client";

import { useId } from "react";
import { ArrowDown, ArrowUp, type LucideIcon } from "lucide-react";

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

function Sparkline({ values, up }: { values: number[]; up: boolean | null }) {
  const gradId = useId().replace(/:/g, "");
  const color = up == null ? "#A9A498" : up ? "#1F6F4A" : "#A8332B";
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
      className="h-[4.5rem] w-full max-w-[11rem] shrink-0"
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
  const deltaColor =
    deltaPct == null ? "text-ledger-ink-3" : deltaPct >= 0 ? "text-ledger-pos" : "text-ledger-neg";

  return (
    <div className="relative w-full min-w-0 overflow-hidden rounded-[3px] border border-ledger-rule border-t-[3px] border-t-ledger-ink bg-ledger-surface px-4 py-5">
      <div className="relative flex items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="mb-3 inline-flex h-7 w-7 items-center justify-center rounded-[3px] bg-ledger-ink text-quick-yellow">
            <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
          </div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
            {title}
          </p>
          <p className="mt-2 font-serif text-[25px] font-normal leading-none tabular-nums lining-nums text-ledger-ink">
            {value}
          </p>
          <p className="mt-2 text-[11.5px] text-ledger-ink-2">{subtitle}</p>
          {deltaPct !== undefined && (
            <p className={`mt-1 inline-flex items-center gap-0.5 text-[11.5px] font-semibold ${deltaColor}`}>
              {deltaPct == null ? (
                "—"
              ) : (
                <>
                  {deltaPct >= 0 ? (
                    <ArrowUp className="h-3 w-3" strokeWidth={1.75} aria-hidden />
                  ) : (
                    <ArrowDown className="h-3 w-3" strokeWidth={1.75} aria-hidden />
                  )}
                  {`${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%${deltaHint ? ` ${deltaHint}` : ""}`}
                </>
              )}
            </p>
          )}
        </div>
        <Sparkline values={trend} up={up} />
      </div>
    </div>
  );
}
