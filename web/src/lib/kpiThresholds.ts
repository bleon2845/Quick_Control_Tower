export function quantityReceivedPctAccent(
  pct: number | null | undefined,
): "green" | "yellow" | "red" {
  if (pct == null || Number.isNaN(pct)) return "red";
  if (pct >= 95) return "green";
  if (pct >= 90) return "yellow";
  return "red";
}
