"use client";

import { ArrowDown, ArrowUp, Minus, type LucideIcon } from "lucide-react";
import { useUiTheme } from "@/context/UiThemeContext";
import { formatNumber } from "@/lib/kpiFormat";
import { accentToStatus, STATUS_CLASSES } from "@/lib/financeStatus";

type FinanceMetricCardProps = {
  title: string;
  value: string;
  accentColor?: string;
  lines?: string[];
  subtitle?: string;
  compact?: boolean;
  /** Taller card with larger value — used for Budget Compliance summary KPIs. */
  prominent?: boolean;
  /** Larger main value with detail lines right-aligned (Commercial / New Customers). */
  splitDetails?: boolean;
  /** Bump main value size (e.g. Transport funnel) without growing card padding. */
  largeValue?: boolean;
  deltaPct?: number | null;
  deltaHint?: string;
  icon?: LucideIcon;
  statusLabel?: string;
};

function DarkCard({
  title,
  value,
  accentColor = "#FDD402",
  lines = [],
  subtitle,
  compact = false,
  prominent = false,
  splitDetails = false,
  largeValue = false,
  deltaPct,
  deltaHint = "",
}: FinanceMetricCardProps) {
  const isWhite = accentColor.toUpperCase() === "#FFFFFF";
  const isSilver = accentColor.toUpperCase() === "#A5A5A5";
  const paddingClass = prominent
    ? "px-3 py-5"
    : splitDetails
      ? "p-4 sm:p-5"
      : compact
        ? "p-3"
        : "p-4 sm:p-5";
  const titleClass = prominent || splitDetails
    ? "text-[10px]"
    : compact
      ? "text-[9px]"
      : "text-[10px]";
  const valueClass = largeValue
    ? "text-4xl sm:text-5xl"
    : prominent
      ? "text-2xl sm:text-3xl"
      : splitDetails
        ? "text-xl sm:text-2xl 2xl:text-3xl"
        : compact
          ? "text-lg"
          : "mt-2 text-2xl sm:text-3xl";
  const lineClass = splitDetails
    ? "text-xs sm:text-sm leading-snug"
    : compact
      ? "mt-0.5 text-[10px]"
      : "mt-1 text-xs";
  const lineColor = isWhite ? "rgba(255,255,255,0.7)" : `${accentColor}cc`;

  return (
    <div
      className={`relative w-full min-w-0 overflow-hidden rounded-xl border ${paddingClass}`}
      style={{
        borderColor: isWhite
          ? "rgba(255,255,255,0.15)"
          : isSilver
            ? "rgba(165,165,165,0.35)"
            : `${accentColor}55`,
        background: isWhite
          ? "linear-gradient(135deg, rgba(255,255,255,0.08), rgba(0,0,0,0.5))"
          : isSilver
            ? "linear-gradient(135deg, rgba(165,165,165,0.18), rgba(0,0,0,0.55))"
            : `linear-gradient(135deg, ${accentColor}22, rgba(0,0,0,0.55))`,
      }}
    >
      <span
        className="absolute right-3 top-3 h-2 w-2 rounded-full opacity-80"
        style={{ backgroundColor: accentColor }}
      />
      <p className={`pr-4 font-semibold uppercase tracking-widest text-quick-gray-light ${titleClass}`}>
        {title}
      </p>

      {splitDetails ? (
        <div className="mt-2 flex min-w-0 flex-wrap items-end justify-between gap-x-3 gap-y-1.5">
          <p
            className={`max-w-full shrink-0 font-display font-bold leading-tight ${valueClass}`}
            style={{ color: isWhite ? "#FFFFFF" : accentColor }}
          >
            {value}
          </p>
          {(lines.length > 0 || subtitle) && (
            <div className="min-w-[8.5rem] max-w-full grow space-y-0.5 text-right">
              {subtitle && (
                <p className={`${lineClass} break-words`} style={{ color: lineColor }}>
                  {subtitle}
                </p>
              )}
              {lines.map((line) => (
                <p key={line} className={`${lineClass} break-words`} style={{ color: lineColor }}>
                  {line}
                </p>
              ))}
            </div>
          )}
        </div>
      ) : (
        <>
          <p
            className={`mt-2 font-display font-bold leading-none ${valueClass}`}
            style={{ color: isWhite ? "#FFFFFF" : accentColor }}
          >
            {value}
          </p>
          {subtitle && (
            <p
              className={`${compact ? "mt-1 text-[10px]" : "mt-2 text-xs"}`}
              style={{ color: isWhite ? "rgba(255,255,255,0.75)" : `${accentColor}cc` }}
            >
              {subtitle}
            </p>
          )}
          {lines.map((line) => (
            <p
              key={line}
              className={lineClass}
              style={{ color: isWhite ? "rgba(255,255,255,0.7)" : `${accentColor}aa` }}
            >
              {line}
            </p>
          ))}
          {deltaPct !== undefined && (
            <p
              className={`${compact ? "mt-0.5 text-[10px]" : "mt-1 text-xs"} font-semibold`}
              style={{
                color:
                  deltaPct == null
                    ? "rgba(255,255,255,0.45)"
                    : deltaPct >= 0
                      ? "#34d399"
                      : "#f87171",
              }}
            >
              {deltaPct == null
                ? "—"
                : `${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%${deltaHint ? ` ${deltaHint}` : ""}`}
            </p>
          )}
        </>
      )}
    </div>
  );
}

function LedgerStatusMeta({ status, label }: { status: ReturnType<typeof accentToStatus>; label: string }) {
  const Icon = status === "pos" ? ArrowUp : status === "neg" ? ArrowDown : Minus;
  const color =
    status === "pos"
      ? "text-ledger-pos"
      : status === "neg"
        ? "text-ledger-neg"
        : "text-ledger-mid";
  return (
    <span className={`inline-flex shrink-0 items-center gap-0.5 text-[11px] font-semibold ${color}`}>
      <Icon className="h-3 w-3" strokeWidth={1.75} aria-hidden />
      {label}
    </span>
  );
}

function LedgerCard({
  title,
  value,
  accentColor = "#FDD402",
  lines = [],
  subtitle,
  compact = false,
  prominent = false,
  splitDetails = false,
  largeValue = false,
  deltaPct,
  deltaHint = "",
  icon: Icon,
  statusLabel,
}: FinanceMetricCardProps) {
  const status = accentToStatus(accentColor);
  const styles = STATUS_CLASSES[status];
  const valueSize = largeValue
    ? "text-[25px] sm:text-[28px]"
    : prominent
      ? "text-[25px]"
      : compact
        ? "text-[21px]"
        : splitDetails
          ? "text-[21px] sm:text-[25px]"
          : "text-[25px]";
  const paddingClass = prominent || splitDetails ? "px-3.5 py-4" : compact ? "px-3 py-3" : "px-3.5 py-4";

  const valueEl = (
    <p className={`font-serif font-normal leading-none tabular-nums lining-nums ${valueSize} ${styles.value}`}>
      {value}
    </p>
  );

  const lineEls = (
    <>
      {subtitle && <p className="mt-1.5 text-[11.5px] leading-snug text-ledger-ink-2">{subtitle}</p>}
      {lines.map((line) => (
        <p key={line} className="mt-0.5 text-[11.5px] leading-snug text-ledger-ink-2">
          {line}
        </p>
      ))}
    </>
  );

  const deltaEl =
    deltaPct === undefined ? null : (
      <p
        className={`mt-1 inline-flex items-center gap-0.5 text-[11.5px] font-semibold ${
          deltaPct == null
            ? "text-ledger-ink-3"
            : deltaPct >= 0
              ? "text-ledger-pos"
              : "text-ledger-neg"
        }`}
      >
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
    );

  return (
    <div
      className={`relative w-full min-w-0 overflow-hidden rounded-[3px] border border-ledger-rule bg-ledger-surface ${styles.bar} ${paddingClass}`}
    >
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          {Icon && (
            <span
              className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[3px] ${styles.chipBg} ${styles.chipIcon}`}
            >
              <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
            </span>
          )}
          <p className="truncate text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
            {title}
          </p>
        </div>
        {statusLabel ? <LedgerStatusMeta status={status} label={statusLabel} /> : null}
      </div>

      {splitDetails ? (
        <div className="flex min-w-0 flex-wrap items-end justify-between gap-x-3 gap-y-1.5">
          <div className="min-w-0 shrink-0">{valueEl}</div>
          {(lines.length > 0 || subtitle) && (
            <div className="min-w-[8.5rem] max-w-full grow text-right">{lineEls}</div>
          )}
        </div>
      ) : (
        <>
          {valueEl}
          {lineEls}
          {deltaEl}
        </>
      )}
    </div>
  );
}

export default function FinanceMetricCard(props: FinanceMetricCardProps) {
  const theme = useUiTheme();
  if (theme === "ledger") return <LedgerCard {...props} />;
  return <DarkCard {...props} />;
}

export function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

export function FinanceMetricCardRow({
  children,
  prominent = false,
  splitDetails = false,
}: {
  children: React.ReactNode;
  prominent?: boolean;
  splitDetails?: boolean;
}) {
  const minCol = splitDetails ? "minmax(min(100%, 16.5rem), 1fr)" : "minmax(120px,1fr)";

  return (
    <div
      className="mb-6 grid w-full gap-2"
      style={{ gridTemplateColumns: `repeat(auto-fit, ${minCol})` }}
    >
      {children}
    </div>
  );
}

export function avgGrowthLabel(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "Avg. growth: —";
  return `Avg. growth: ${pct >= 0 ? "+" : ""}${pct.toFixed(1)}%`;
}
