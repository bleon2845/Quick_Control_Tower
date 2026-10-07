"use client";

import { memo, type CSSProperties } from "react";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { formatDecimal, formatNumber, formatPct } from "@/lib/kpiFormat";
import type { SummaryDelta } from "@/types/kpi";

type KpiCardProps = {
  label: string;
  value: string;
  sublabel?: string;
  accent?: "yellow" | "green" | "red" | "neutral";
  plain?: boolean;
  delta?: SummaryDelta;
  deltaDrivesAccent?: boolean;
  reserveSublabelSpace?: boolean;
  reserveDeltaSpace?: boolean;
};

const accentStyles = {
  yellow: {
    card: "border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/15 to-quick-black/60",
    value: "text-quick-yellow",
    dot: "bg-quick-yellow",
  },
  green: {
    card: "border-emerald-400/35 bg-gradient-to-br from-emerald-400/10 to-quick-black/60",
    value: "text-emerald-400",
    dot: "bg-emerald-400",
  },
  red: {
    card: "border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60",
    value: "text-red-400",
    dot: "bg-red-400",
  },
  neutral: {
    card: "border-white/10 bg-gradient-to-br from-white/5 to-quick-black/60",
    value: "text-white",
    dot: "bg-quick-gray-light",
  },
};

const deltaTextStyles = {
  positive: "text-emerald-400",
  negative: "text-red-400",
  neutral: "text-quick-yellow",
};

function sentimentToAccent(sentiment: SummaryDelta["sentiment"]): KpiCardProps["accent"] {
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
  if (kind === "percent") {
    return `Prior: ${formatPct(delta.priorValue)}`;
  }
  if (kind === "decimal") {
    return `Prior: ${formatDecimal(delta.priorValue, 1)}`;
  }
  if (delta.unit) {
    return `Prior: ${formatNumber(delta.priorValue)} ${delta.unit}`;
  }
  return `Prior: ${formatNumber(delta.priorValue)}`;
}

function SublabelRow({
  sublabel,
  reserveSpace,
}: {
  sublabel?: string;
  reserveSpace?: boolean;
}) {
  if (!sublabel && !reserveSpace) return null;

  return (
    <p className="mt-2 min-h-5 text-xs leading-5 text-quick-gray-light">
      {sublabel ?? "\u00A0"}
    </p>
  );
}

function DeltaIndicator({
  delta,
  accent,
}: {
  delta: SummaryDelta;
  accent?: KpiCardProps["accent"];
}) {
  const Icon =
    delta.direction === "up" ? TrendingUp : delta.direction === "down" ? TrendingDown : Minus;
  const colorClass = accent ? accentStyles[accent].value : deltaTextStyles[delta.sentiment];
  const priorText = formatPriorValue(delta);

  return (
    <div className="mt-2 space-y-0.5">
      <div className={`flex items-center gap-1 text-sm font-semibold ${colorClass}`}>
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
        <span>{formatDeltaPct(delta.pctChange)}</span>
      </div>
      {priorText && <p className="text-[10px] text-quick-gray-light">{priorText}</p>}
      {delta.comparisonLabel && (
        <p className="text-[10px] text-quick-gray-light">{delta.comparisonLabel}</p>
      )}
    </div>
  );
}

function DeltaSlot({
  delta,
  reserveSpace,
  accent,
}: {
  delta?: SummaryDelta;
  reserveSpace?: boolean;
  accent?: KpiCardProps["accent"];
}) {
  if (delta) return <DeltaIndicator delta={delta} accent={accent} />;
  if (reserveSpace) return <div className="mt-2 min-h-[3.25rem]" aria-hidden />;
  return null;
}

export default memo(function KpiCard({
  label,
  value,
  sublabel,
  accent = "neutral",
  plain = false,
  delta,
  deltaDrivesAccent = false,
  reserveSublabelSpace = false,
  reserveDeltaSpace = false,
}: KpiCardProps) {
  const resolvedAccent =
    (deltaDrivesAccent && delta ? sentimentToAccent(delta.sentiment) : accent) ?? "neutral";
  const style = accentStyles[resolvedAccent];
  const showAccentCard = !plain || deltaDrivesAccent;

  if (!showAccentCard) {
    return (
      <div className="rounded-xl border border-white/10 bg-quick-black/40 p-4 sm:p-5">
        <p className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
        <p className="mt-2 font-display text-2xl font-bold leading-none text-white sm:text-3xl">{value}</p>
        <SublabelRow sublabel={sublabel} reserveSpace={reserveSublabelSpace} />
        <DeltaSlot delta={delta} reserveSpace={reserveDeltaSpace} accent={resolvedAccent} />
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-xl border p-4 sm:p-5 ${style.card}`}>
      <span className={`absolute right-3 top-3 h-2 w-2 rounded-full ${style.dot} opacity-80`} />
      <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
      <p className={`mt-2 font-display text-2xl font-bold leading-none sm:text-3xl ${style.value}`}>{value}</p>
      <SublabelRow sublabel={sublabel} reserveSpace={reserveSublabelSpace} />
      <DeltaSlot delta={delta} reserveSpace={reserveDeltaSpace} accent={resolvedAccent} />
    </div>
  );
});

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2
      className="mb-4 mt-6 pb-2 sm:text-lg"
      style={{
        color: "var(--section-title-color, #FDD402)",
        fontFamily: "var(--section-title-font, var(--font-outfit), system-ui, sans-serif)",
        fontSize: "var(--section-title-size, 1rem)",
        fontWeight: "var(--section-title-weight, 700)" as CSSProperties["fontWeight"],
        letterSpacing: "var(--section-title-tracking, 0.025em)",
        textTransform: "var(--section-title-transform, uppercase)" as CSSProperties["textTransform"],
        borderTop: "var(--section-title-border-top, none)",
        borderBottom: "var(--section-title-border-bottom, 1px solid rgba(253, 212, 2, 0.2))",
        paddingTop: "var(--section-title-padding-top, 0px)",
      }}
    >
      {children}
    </h2>
  );
}

export function HelpPanel({ title, body }: { title: string; body: string }) {
  return (
    <div className="mt-4 rounded-xl border border-blue-400/20 bg-blue-400/5 p-4 text-sm">
      <p className="font-semibold text-blue-300">{title}</p>
      <p className="mt-2 whitespace-pre-wrap text-quick-gray-light">{body.replace(/\*\*/g, "")}</p>
    </div>
  );
}

export function KpiGrid({ children, cols = 3 }: { children: React.ReactNode; cols?: 3 | 4 | 5 | 6 }) {
  const colClass =
    cols === 6
      ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
      : cols === 5
        ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
        : cols === 4
          ? "sm:grid-cols-2 lg:grid-cols-4"
          : "sm:grid-cols-2 lg:grid-cols-3";

  return <div className={`grid gap-3 ${colClass}`}>{children}</div>;
}
