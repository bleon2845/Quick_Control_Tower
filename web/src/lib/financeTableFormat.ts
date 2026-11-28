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

/** Transporte todavía pinta con esta función. Finanzas lee el estado de la API. */
export function growthCellTone(value: unknown): FinanceCellTone | null {
  const text = String(value ?? "").trim();
  if (!text || text === "—") return null;
  const num = parseDisplayPct(text);
  if (num == null) return null;
  if (num < 0) return "neg";
  if (num > 0) return "pos";
  return "neutral";
}

export function isGrowthColumn(column: string): boolean {
  if (column === "Avg Growth %") return true;
  if (column.includes("Δ%") || column.endsWith("Δ%")) return true;
  const upper = column.toUpperCase();
  // Only MoM / growth columns get Commercial YTD tone (not % Profit margin)
  if (upper.includes("GROWTH")) return true;
  return false;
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

const MONTH_INDEX: Record<string, number> = {
  Jan: 1,
  Feb: 2,
  Mar: 3,
  Apr: 4,
  May: 5,
  Jun: 6,
  Jul: 7,
  Aug: 8,
  Sep: 9,
  Oct: 10,
  Nov: 11,
  Dec: 12,
};

function monthColumnSortKey(column: string): number | null {
  const match = /^([A-Za-z]{3})\s+(\d{4})$/.exec(column.trim());
  if (!match) return null;
  const month = MONTH_INDEX[match[1]];
  if (!month) return null;
  return Number(match[2]) * 12 + month;
}

/** Month amount, then that month's Δ%, in calendar order. Avg Growth % before the analysis month. */
export function orderFinanceMonthGrowthColumns(columns: string[]): string[] {
  if (columns.length === 0) return columns;
  const seen = new Set(columns);
  const labels = columns.filter((column) => isLabelColumn(column, columns));
  const avgCol = "Avg Growth %";
  const amounts = columns.filter(
    (column) =>
      !labels.includes(column) && column !== avgCol && !column.endsWith("Δ%"),
  );
  amounts.sort((left, right) => {
    const leftKey = monthColumnSortKey(left);
    const rightKey = monthColumnSortKey(right);
    if (leftKey != null && rightKey != null && leftKey !== rightKey) {
      return leftKey - rightKey;
    }
    return left.localeCompare(right);
  });
  const analysisCol = amounts.length > 1 ? amounts[amounts.length - 1] : null;
  const ordered: string[] = [...labels];
  for (const column of amounts) {
    if (column === analysisCol) continue;
    ordered.push(column);
    const growthCol = `${column} Δ%`;
    if (seen.has(growthCol)) ordered.push(growthCol);
  }
  if (seen.has(avgCol)) ordered.push(avgCol);
  if (analysisCol) ordered.push(analysisCol);
  for (const column of columns) {
    if (!ordered.includes(column)) ordered.push(column);
  }
  return ordered;
}

export function resolveFinanceTableColumns(
  rows: Record<string, unknown>[],
  explicit?: string[],
): string[] {
  const keys = rows[0] ? Object.keys(rows[0]) : [];
  const source =
    explicit && explicit.length > 0
      ? [
          ...explicit.filter((column) => keys.length === 0 || keys.includes(column)),
          ...keys.filter((column) => !explicit.includes(column)),
        ]
      : keys;
  return orderFinanceMonthGrowthColumns(source);
}
