export function isGrowthColumn(column: string): boolean {
  if (column === "Avg Growth %") return true;
  if (column.includes("Δ%") || column.endsWith("Δ%")) return true;
  const upper = column.toUpperCase();
  // Only MoM / growth columns get Commercial YTD tone (not % Profit margin)
  if (upper.includes("GROWTH")) return true;
  return false;
}

export function isComplianceColumn(column: string): boolean {
  const upper = column.toUpperCase();
  return upper.includes("COMPL") && column.includes("%");
}

export function parseDisplayPct(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (value == null) return null;
  let text = String(value).trim().replace(/\s/g, "");
  if (!text || text === "—" || text === "-" || text === "–") return null;
  text = text.replace(/%/g, "").replace(/\+/g, "");
  if (!text || text === "—" || text === "-" || text === "–") return null;
  if (text.includes(",") && text.includes(".")) {
    text =
      text.lastIndexOf(",") > text.lastIndexOf(".")
        ? text.replace(/\./g, "").replace(",", ".")
        : text.replace(/,/g, "");
  } else if (text.includes(",")) {
    text = text.replace(",", ".");
  }
  const parsed = Number(text);
  return Number.isFinite(parsed) ? parsed : null;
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
