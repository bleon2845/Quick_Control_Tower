export type FinanceStatus = "pos" | "mid" | "neg" | "ink" | "neutral";

/** Maps an accent that already arrived from the API. The thresholds stay here. */
export function accentToStatus(accentColor?: string): FinanceStatus {
  const color = (accentColor ?? "#FDD402").toUpperCase();
  if (color === "#4ADE80") return "pos";
  if (color === "#FF5C5C") return "neg";
  if (color === "#FFFFFF") return "ink";
  if (color === "#A5A5A5") return "neutral";
  if (color === "#FDD402") return "mid";
  return "mid";
}
