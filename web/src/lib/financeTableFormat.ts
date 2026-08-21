/** Semantic tone for finance table cells (maps to .fin-pos / .fin-neg / .fin-neutral in globals.css). */
export type FinanceCellTone = "pos" | "neg" | "neutral";

/** Parse display percentages (European `98,50%` or US `98.50%`). */
export function parseDisplayPct(value: string): number | null {
  const text = value.trim().replace(/%$/, "").trim();
  if (!text || text === "—" || text === "-") return null;

  const normalized = text.includes(",")
    ? text.replace(/\./g, "").replace(",", ".")
    : text;
  const num = parseFloat(normalized);
  return Number.isNaN(num) ? null : num;
}

export function isComplianceForecastColumn(column: string): boolean {
  const upper = column.toUpperCase();
  return upper.includes("COMPL") && column.includes("%");
}

export function complianceCellTone(value: string, column: string): FinanceCellTone | null {
  if (!isComplianceForecastColumn(column)) return null;
  const pct = parseDisplayPct(value);
  if (pct == null) return null;
  if (pct < 90) return "neg";
  if (pct < 98) return "neutral";
  return "pos";
}

export function isGrowthColumn(column: string): boolean {
  if (column === "Avg Growth %") return true;
  if (column.includes("Δ%") || column.endsWith("Δ%")) return true;
  const upper = column.toUpperCase();
  // Only MoM / growth columns get Commercial YTD tone (not % Profit margin)
  if (upper.includes("GROWTH")) return true;
  return false;
}

export function growthCellTone(value: unknown): FinanceCellTone | null {
  const text = String(value ?? "").trim();
  if (!text || text === "—") return null;
  const num = parseDisplayPct(text);
  if (num == null) return null;
  if (num < 0) return "neg";
  if (num > 0) return "pos";
  return "neutral";
}

export function toneClassName(tone: FinanceCellTone | null): string {
  if (!tone) return "";
  return `fin-${tone}`;
}

export function isLabelColumn(column: string, columns?: string[]): boolean {
  if (column === "BL" || column === "BDM" || column === "ASSIGNED BDM") return true;
  if (columns?.length && column === columns[0]) return true;
  return false;
}
