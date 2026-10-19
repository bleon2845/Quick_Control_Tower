"use client";

import { ArrowDown, ArrowUp, Minus, type LucideIcon } from "lucide-react";
import { useUiTheme } from "@/context/UiThemeContext";
import { formatNumber } from "@/lib/kpiFormat";
import { LEDGER_COLORS } from "@/components/kpi/charts/theme";
import { accentToStatus, STATUS_BAR_COLOR, STATUS_CLASSES, STATUS_EDGE_COLOR } from "@/lib/financeStatus";

function funnelEdgeColor(accentColor: string): string | undefined {
  return LEDGER_COLORS.funnel.find((color) => color.toUpperCase() === accentColor.toUpperCase());
}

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
  /** Extra classes on the card shell (e.g. flex-1 to match sibling height). */
  className?: string;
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
  className = "",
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
      className={`relative w-full min-w-0 overflow-hidden rounded-xl border ${paddingClass} ${className}`}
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

const BARE_PCT = /^(-?\d+(?:\.\d+)?)%$/;

function growthToneClass(text: string): string {
  const match = /Avg\. growth:\s*([+-]?\d+(?:\.\d+)?)%/.exec(text);
  if (!match) return "";
  const value = Number(match[1]);
  if (!Number.isFinite(value)) return "";
  if (value > 0) return "font-semibold text-ledger-pos";
  if (value < 0) return "font-semibold text-ledger-neg";
  return "font-semibold text-ledger-mid";
}

function cardProgressPct(title: string, value: string, lines: string[]): number | null {
  for (const line of lines) {
    const match = BARE_PCT.exec(line.trim());
    if (!match) continue;
    const n = Number(match[1]);
    if (Number.isFinite(n)) return Math.min(100, Math.max(0, n));
  }
  if (title.includes("%")) {
    const match = BARE_PCT.exec(value.trim());
    if (match) {
      const n = Number(match[1]);
      if (Number.isFinite(n)) return Math.min(100, Math.max(0, n));
    }
  }
  return null;
}

function LedgerStatusBadge({
  status,
  label,
}: {
  status: ReturnType<typeof accentToStatus>;
  label: string;
}) {
  const Icon = status === "pos" ? ArrowUp : status === "neg" ? ArrowDown : Minus;
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-0.5 rounded-[4px] px-1.5 py-0.5 text-[11px] font-semibold ${STATUS_CLASSES[status].badge}`}
    >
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
  deltaPct,
  deltaHint = "",
  icon: Icon,
  statusLabel,
  className = "",
}: FinanceMetricCardProps) {
  const status = accentToStatus(accentColor);
  const styles = STATUS_CLASSES[status];
  const showBadge = Boolean(statusLabel) && (status === "pos" || status === "mid" || status === "neg");
  const detailParts = [subtitle, ...lines].filter((part): part is string => Boolean(part && part.trim()));
  const growthParts = detailParts.filter((part) => /Avg\. growth:/.test(part));
  const inlineParts = detailParts.filter((part) => !/Avg\. growth:/.test(part));
  const progress = cardProgressPct(title, value, lines);
  const valueSize = compact ? "text-[22px]" : "text-[25px]";

  return (
    <div
      className={`relative flex w-full min-w-0 flex-col overflow-hidden rounded-[6px] border border-ledger-rule bg-ledger-surface shadow-[0_1px_2px_rgba(28,27,25,0.05)] ${
        compact ? "px-3 py-3" : "px-3.5 py-3.5"
      } ${className}`}
      style={{ borderLeftWidth: 3, borderLeftColor: funnelEdgeColor(accentColor) ?? STATUS_EDGE_COLOR[status] }}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 truncate text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
          {title}
        </p>
        {Icon ? (
          <span
            className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] ${styles.chip}`}
          >
            <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          </span>
        ) : null}
      </div>

      <p
        className={`mt-2 font-sans font-semibold leading-none tracking-[-0.4px] text-ledger-ink tabular-nums ${valueSize}`}
      >
        {value}
      </p>

      {(showBadge || inlineParts.length > 0 || deltaPct !== undefined) && (
        <div className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[11.5px] leading-snug text-ledger-ink-2">
          {showBadge && statusLabel ? <LedgerStatusBadge status={status} label={statusLabel} /> : null}
          {showBadge && inlineParts.length > 0 ? <span aria-hidden>·</span> : null}
          {inlineParts.map((part, index) => (
            <span key={`${part}-${index}`} className="inline-flex items-center gap-1.5">
              {index > 0 ? <span aria-hidden>·</span> : null}
              {part}
            </span>
          ))}
          {deltaPct !== undefined && (
            <>
              {(showBadge || inlineParts.length > 0) && <span aria-hidden>·</span>}
              <span
                className={`inline-flex items-center gap-0.5 font-semibold ${
                  deltaPct == null ? "text-ledger-ink-3" : deltaPct >= 0 ? "text-ledger-pos" : "text-ledger-neg"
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
              </span>
            </>
          )}
        </div>
      )}

      {growthParts.map((part) => (
        <p key={part} className="mt-1 flex items-center gap-1.5 text-[11.5px] leading-snug text-ledger-ink-2">
          <span aria-hidden>·</span>
          <span className={growthToneClass(part)}>{part}</span>
        </p>
      ))}

      {progress != null && (
        <div className="mt-3 h-1 overflow-hidden rounded-full bg-ledger-rule-soft" aria-hidden>
          <div
            className="h-full rounded-full"
            style={{ width: `${progress}%`, backgroundColor: STATUS_BAR_COLOR[status] }}
          />
        </div>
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
