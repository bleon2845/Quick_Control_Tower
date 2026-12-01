"use client";

import { Children, memo } from "react";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { formatDecimal, formatNumber, formatPct } from "@/lib/kpiFormat";
import type { SummaryDelta } from "@/types/kpi";

type Accent = "yellow" | "green" | "red" | "neutral" | "warn";

type KpiCardProps = {
  label: string;
  value: string;
  sublabel?: string;
  badge?: string;
  accent?: Accent;
  plain?: boolean;
  highlighted?: boolean;
  delta?: SummaryDelta;
  deltaDrivesAccent?: boolean;
  reserveSublabelSpace?: boolean;
  reserveDeltaSpace?: boolean;
};

function sentimentToAccent(sentiment: SummaryDelta["sentiment"]): Accent {
  if (sentiment === "positive") return "green";
  if (sentiment === "negative") return "red";
  return "yellow";
}

function formatDeltaPct(pctChange: number | null | undefined): string {
  if (pctChange == null || Number.isNaN(pctChange)) return "—";
  const sign = pctChange > 0 ? "+" : "";
  return `${sign}${pctChange}%`;
}

function formatPriorValue(delta: SummaryDelta): string | null {
  if (delta.priorValue == null || Number.isNaN(delta.priorValue)) return null;
  const kind = delta.valueKind ?? "count";
  if (kind === "percent") return `Prior: ${formatPct(delta.priorValue)}`;
  if (kind === "decimal") return `Prior: ${formatDecimal(delta.priorValue, 1)}`;
  if (delta.unit) return `Prior: ${formatNumber(delta.priorValue)} ${delta.unit}`;
  return `Prior: ${formatNumber(delta.priorValue)}`;
}

const EDGE: Record<Accent, string> = {
  green: "border-l-cabina-pos",
  red: "border-l-cabina-neg",
  warn: "border-l-cabina-warn",
  yellow: "border-l-cabina-y",
  neutral: "border-l-transparent",
};

const DELTA: Record<SummaryDelta["sentiment"], string> = {
  positive: "text-cabina-pos",
  negative: "text-cabina-neg",
  neutral: "text-cabina-t2",
};

function KpiCardView({
  label,
  value,
  sublabel,
  badge,
  accent,
  highlighted,
  delta,
  reserveSublabelSpace,
  reserveDeltaSpace,
}: {
  label: string;
  value: string;
  sublabel?: string;
  badge?: string;
  accent: Accent;
  highlighted?: boolean;
  delta?: SummaryDelta;
  reserveSublabelSpace: boolean;
  reserveDeltaSpace: boolean;
}) {
  const prior = delta ? formatPriorValue(delta) : null;
  return (
    <article
      className={`flex h-full w-full flex-col rounded-xl border border-l-[3px] p-[14px_16px_12px] shadow-card ${EDGE[accent]} ${
        highlighted ? "cabina-kpi-hot" : "border-cabina-b1 bg-cabina-s1"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="min-w-0 truncate text-[12.5px] font-medium text-cabina-t2">{label}</p>
        {badge ? (
          <span className="inline-flex h-5 shrink-0 items-center rounded-md border border-cabina-b1 bg-cabina-s3 px-2 text-[12px] font-medium text-cabina-t2">
            {badge}
          </span>
        ) : null}
      </div>
      <p className="mt-3 text-[28px] font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums">{value}</p>
      {sublabel || reserveSublabelSpace ? (
        <p className="mt-2 min-h-5 text-[11.5px] text-cabina-t2">{sublabel ?? "\u00A0"}</p>
      ) : null}
      {delta ? (
        <div className={`mt-1.5 inline-flex flex-wrap items-center gap-1 text-[12px] font-medium ${DELTA[delta.sentiment]}`}>
          {delta.direction === "up" ? (
            <TrendingUp className="h-3.5 w-3.5" aria-hidden />
          ) : delta.direction === "down" ? (
            <TrendingDown className="h-3.5 w-3.5" aria-hidden />
          ) : (
            <Minus className="h-3.5 w-3.5" aria-hidden />
          )}
          <span>{formatDeltaPct(delta.pctChange)}</span>
          {delta.comparisonLabel ? <span className="font-normal text-cabina-t2">{delta.comparisonLabel}</span> : null}
          {prior ? <span className="font-normal text-cabina-t3">{prior}</span> : null}
        </div>
      ) : reserveDeltaSpace ? (
        <div className="mt-1.5 min-h-5" aria-hidden />
      ) : null}
    </article>
  );
}

function KpiCard({
  label,
  value,
  sublabel,
  badge,
  accent = "neutral",
  highlighted = false,
  delta,
  deltaDrivesAccent = false,
  reserveSublabelSpace = false,
  reserveDeltaSpace = false,
}: KpiCardProps) {
  const resolved = deltaDrivesAccent && delta ? sentimentToAccent(delta.sentiment) : accent;
  return (
    <KpiCardView
      label={label}
      value={value}
      sublabel={sublabel}
      badge={badge}
      accent={resolved}
      highlighted={highlighted}
      delta={delta}
      reserveSublabelSpace={reserveSublabelSpace}
      reserveDeltaSpace={reserveDeltaSpace}
    />
  );
}

export default memo(KpiCard);

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <div className="mb-2.5 mt-6 flex h-[30px] items-center gap-2">
      <span className="h-[18px] w-1 shrink-0 rounded-sm bg-cabina-y" aria-hidden />
      <h2 className="shrink-0 text-[17px] font-semibold tracking-[-0.015em] text-cabina-t1">{children}</h2>
      <span className="h-px min-w-4 flex-1 bg-cabina-b2" aria-hidden />
    </div>
  );
}

export function KpiGrid({
  children,
  cols = 3,
  singleLine = false,
}: {
  children: React.ReactNode;
  cols?: 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9;
  singleLine?: boolean;
}) {
  if (singleLine) {
    const count = Children.toArray(children).length;
    const columns = [
      "grid-cols-1",
      "grid-cols-1",
      "grid-cols-2",
      "grid-cols-3",
      "grid-cols-4",
      "grid-cols-5",
      "grid-cols-6",
      "grid-cols-7",
      "grid-cols-8",
      "grid-cols-9",
    ][count] ?? "grid-cols-7";
    return <div className={`grid w-full gap-3 ${columns}`}>{children}</div>;
  }
  const colClass =
    cols === 9
      ? "sm:grid-cols-2 xl:grid-cols-4"
      : cols === 8
        ? "sm:grid-cols-2 xl:grid-cols-4"
        : cols === 7
          ? "sm:grid-cols-2 xl:grid-cols-4"
          : cols === 6
            ? "sm:grid-cols-2 lg:grid-cols-3"
            : cols === 5
              ? "sm:grid-cols-2 xl:grid-cols-4"
              : cols === 4
                ? "sm:grid-cols-2 xl:grid-cols-4"
                : cols === 2
                  ? "sm:grid-cols-2"
                  : "sm:grid-cols-2 lg:grid-cols-3";
  return <div className={`grid grid-cols-1 gap-3 ${colClass}`}>{children}</div>;
}
