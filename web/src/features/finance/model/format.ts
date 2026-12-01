import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { accentToStatus, type FinanceStatus } from "@/features/finance/model/status";
import type { BadgeTone } from "@/shared/ui/status-badge";

export { formatPct };

export function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

/** Abbreviated amount for KPI cards and chart axes. Full value stays in the tooltip. */
export function compactUsd(value: number): string {
  const abs = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 10_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(2)}K`;
  return formatUsd(value);
}

export function avgGrowthLabel(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "Avg. growth: —";
  return `Avg. growth: ${pct >= 0 ? "+" : ""}${pct.toFixed(1)}%`;
}

export function budgetComplianceLine(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "—";
  return `${pct.toFixed(1)}%`;
}

export function complianceTone(status: string | null | undefined): BadgeTone | null {
  if (status === "positive") return "pos";
  if (status === "warning") return "y";
  if (status === "negative") return "neg";
  return null;
}

export function complianceToneFromPct(pct: number | null | undefined): BadgeTone | null {
  if (pct == null || Number.isNaN(pct)) return null;
  if (pct >= 100) return "pos";
  if (pct >= 90) return "y";
  return "neg";
}

export function isTotalCard(label: string): boolean {
  const key = label.trim().toUpperCase();
  return key === "TOTAL" || key.startsWith("TOTAL ");
}

/** Cabina badge for an accent that already arrived from the API. Thresholds stay in accentToStatus. */
export function statusTone(accentColor?: string): BadgeTone {
  const status: FinanceStatus = accentToStatus(accentColor);
  if (status === "pos") return "pos";
  if (status === "neg") return "neg";
  if (status === "mid") return "y";
  return "n";
}

export function rankingStatusLabel(
  accentColor: string | undefined,
  t: (key: string) => string,
): string | undefined {
  const status = accentToStatus(accentColor);
  if (status === "pos") return t("finance.statusHighest");
  if (status === "mid") return t("finance.statusMid");
  if (status === "neg") return t("finance.statusLowest");
  return undefined;
}

/** Verde al mayor, rojo al menor, amarillo el resto. Un solo valor o empate: neutro. */
export function rankingToneFromAmounts(amounts: number[], value: number): BadgeTone {
  const present = amounts.filter((amount) => Number.isFinite(amount));
  if (present.length < 2) return "n";
  const highest = Math.max(...present);
  const lowest = Math.min(...present);
  if (highest === lowest) return "n";
  if (value === highest) return "pos";
  if (value === lowest) return "neg";
  return "y";
}

export function accentFromTone(tone: BadgeTone): string {
  if (tone === "pos") return "#4ADE80";
  if (tone === "neg") return "#FF5C5C";
  if (tone === "y") return "#FDD402";
  return "#A5A5A5";
}

const BARE_PCT = /^(-?\d+(?:\.\d+)?)%$/;

export function cardProgressPct(title: string, value: string, lines: string[]): number | null {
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

/** El cero es neutro en tarjeta y tabla. */
export function cardGrowthTone(status: string | null | undefined): BadgeTone | null {
  if (status === "positive") return "pos";
  if (status === "negative") return "neg";
  if (status === "neutral") return "n";
  return null;
}

export function tableGrowthTone(status: string | null | undefined): BadgeTone | null {
  return cardGrowthTone(status);
}

export function variationTone(status: string | null | undefined): "pos" | "neg" | "n" {
  if (status === "positive") return "pos";
  if (status === "negative") return "neg";
  return "n";
}
