"use client";

import { memo } from "react";
import { CircleCheck, ClipboardList, Clock, Minus, Percent, TrendingDown, TrendingUp, type LucideIcon } from "lucide-react";
import { useUiTheme } from "@/context/UiThemeContext";
import { STATUS_EDGE_COLOR, type FinanceStatus } from "@/lib/financeStatus";
import { formatDecimal, formatNumber, formatPct } from "@/lib/kpiFormat";
import type { SummaryDelta } from "@/types/kpi";

type KpiCardProps = {
  label: string;
  value: string;
  sublabel?: string;
  badge?: string;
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

const LEDGER_ACCENT: Record<NonNullable<KpiCardProps["accent"]>, FinanceStatus> = {
  green: "pos",
  red: "neg",
  yellow: "mid",
  neutral: "neutral",
};

const LEDGER_ICON: Record<NonNullable<KpiCardProps["accent"]>, LucideIcon> = {
  green: CircleCheck,
  red: Clock,
  yellow: Percent,
  neutral: ClipboardList,
};

function LedgerKpiCard({
  label,
  value,
  sublabel,
  badge,
  accent,
  delta,
  reserveSublabelSpace,
  reserveDeltaSpace,
}: {
  label: string;
  value: string;
  sublabel?: string;
  badge?: string;
  accent: NonNullable<KpiCardProps["accent"]>;
  delta?: SummaryDelta;
  reserveSublabelSpace: boolean;
  reserveDeltaSpace: boolean;
}) {
  const status = LEDGER_ACCENT[accent];
  const Icon = LEDGER_ICON[accent];
  const chip =
    status === "pos"
      ? "bg-ledger-pos-bg text-ledger-pos"
      : status === "neg"
        ? "bg-ledger-neg-bg text-ledger-neg"
        : status === "mid"
          ? "bg-ledger-mid-bg text-ledger-mid"
          : "bg-ledger-neutral-bg text-ledger-ink-2";
  const deltaClass =
    delta?.sentiment === "positive"
      ? "text-ledger-pos"
      : delta?.sentiment === "negative"
        ? "text-ledger-neg"
        : "text-ledger-mid";

  return (
    <div
      className="relative flex w-full min-w-0 flex-col overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface px-3.5 py-3.5 shadow-[0_1px_2px_rgba(28,27,25,0.05)]"
      style={{ borderLeftWidth: 3, borderLeftColor: STATUS_EDGE_COLOR[status] }}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 truncate text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
          {label}
        </p>
        {badge ? (
          <span className={`inline-flex shrink-0 items-center rounded-[6px] px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ${chip}`}>
            {badge}
          </span>
        ) : (
          <span className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] ${chip}`}>
            <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          </span>
        )}
      </div>
      <p className="mt-2 font-sans text-[25px] font-semibold leading-none tracking-[-0.4px] text-ledger-ink tabular-nums">
        {value}
      </p>
      {(sublabel || reserveSublabelSpace) && (
        <p className="mt-2 min-h-5 text-[11.5px] leading-snug text-ledger-ink-2">{sublabel ?? "\u00A0"}</p>
      )}
      {delta ? (
        <div className={`mt-1.5 inline-flex items-center gap-1 text-[11.5px] font-semibold ${deltaClass}`}>
          {delta.direction === "up" ? (
            <TrendingUp className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          ) : delta.direction === "down" ? (
            <TrendingDown className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          ) : (
            <Minus className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          )}
          <span>{formatDeltaPct(delta.pctChange)}</span>
          {delta.comparisonLabel ? (
            <span className="font-normal text-ledger-ink-2">{delta.comparisonLabel}</span>
          ) : null}
        </div>
      ) : reserveDeltaSpace ? (
        <div className="mt-1.5 min-h-5" aria-hidden />
      ) : null}
    </div>
  );
}

export default memo(function KpiCard({
  label,
  value,
  sublabel,
  badge,
  accent = "neutral",
  plain = false,
  delta,
  deltaDrivesAccent = false,
  reserveSublabelSpace = false,
  reserveDeltaSpace = false,
}: KpiCardProps) {
  const theme = useUiTheme();
  const resolvedAccent =
    (deltaDrivesAccent && delta ? sentimentToAccent(delta.sentiment) : accent) ?? "neutral";
  const style = accentStyles[resolvedAccent];
  const showAccentCard = !plain || deltaDrivesAccent;

  if (theme === "ledger") {
    return (
      <LedgerKpiCard
        label={label}
        value={value}
        sublabel={sublabel}
        badge={badge}
        accent={showAccentCard ? resolvedAccent : "neutral"}
        delta={delta}
        reserveSublabelSpace={reserveSublabelSpace}
        reserveDeltaSpace={reserveDeltaSpace}
      />
    );
  }

  if (!showAccentCard) {
    return (
      <div className="rounded-xl border border-white/10 bg-quick-black/40 p-4 sm:p-5">
        <div className="flex items-start justify-between gap-2">
          <p className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
          {badge ? (
            <span className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{badge}</span>
          ) : null}
        </div>
        <p className="mt-2 font-display text-2xl font-bold leading-none text-white sm:text-3xl">{value}</p>
        <SublabelRow sublabel={sublabel} reserveSpace={reserveSublabelSpace} />
        <DeltaSlot delta={delta} reserveSpace={reserveDeltaSpace} accent={resolvedAccent} />
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-xl border p-4 sm:p-5 ${style.card}`}>
      {badge ? null : <span className={`absolute right-3 top-3 h-2 w-2 rounded-full ${style.dot} opacity-80`} />}
      <div className="flex items-start justify-between gap-2">
        <p className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
        {badge ? (
          <span className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{badge}</span>
        ) : null}
      </div>
      <p className={`mt-2 font-display text-2xl font-bold leading-none sm:text-3xl ${style.value}`}>{value}</p>
      <SublabelRow sublabel={sublabel} reserveSpace={reserveSublabelSpace} />
      <DeltaSlot delta={delta} reserveSpace={reserveDeltaSpace} accent={resolvedAccent} />
    </div>
  );
});

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-4 mt-6 border-t-2 border-ledger-ink pt-3 font-serif text-[20px] font-normal text-ledger-ink">
      {children}
    </h2>
  );
}

export function HelpPanel({ title, body }: { title: string; body: string }) {
  return (
    <div className="mt-4 rounded-[6px] border border-ledger-rule border-l-[3px] border-l-ledger-ink bg-ledger-surface p-4 text-sm">
      <p className="font-semibold text-ledger-ink">{title}</p>
      <p className="mt-2 whitespace-pre-wrap text-ledger-ink-2">{body.replace(/\*\*/g, "")}</p>
    </div>
  );
}

export function KpiGrid({
  children,
  cols = 3,
}: {
  children: React.ReactNode;
  cols?: 3 | 4 | 5 | 6 | 7 | 8 | 9;
}) {
  const colClass =
    cols === 9
      ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-9"
      : cols === 8
      ? "sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-8"
      : cols === 7
      ? "sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7"
      : cols === 6
      ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
      : cols === 5
        ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
        : cols === 4
          ? "sm:grid-cols-2 lg:grid-cols-4"
          : "sm:grid-cols-2 lg:grid-cols-3";

  return <div className={`grid gap-3 ${colClass}`}>{children}</div>;
}
