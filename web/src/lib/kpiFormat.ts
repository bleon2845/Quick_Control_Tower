export function formatNumber(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "0";
  return new Intl.NumberFormat("en-US").format(Math.round(value));
}

export function formatDecimal(value: number | null | undefined, digits = 1): string {
  if (value == null || Number.isNaN(value)) return "0";
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatPct(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "0%";
  return `${formatDecimal(value, 1)}%`;
}

export function inFullComplianceAccent(pct: number | null | undefined): "green" | "yellow" | "red" {
  const value = Number(pct);
  if (!Number.isFinite(value) || value < 95) return "red";
  if (value >= 99) return "green";
  return "yellow";
}

export function lateComplianceAccent(pct: number | null | undefined): "green" | "yellow" | "red" {
  const value = Number(pct);
  if (!Number.isFinite(value)) return "red";
  return inFullComplianceAccent(100 - value);
}

export const MONTHS = [
  "All",
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

export function yearOptions(): string[] {
  const current = new Date().getFullYear();
  return ["All", ...Array.from({ length: current + 2 - 2020 }, (_, i) => String(2020 + i))];
}

export function currentKpiYearMonth(now: Date = new Date()): { year: string; month: string } {
  return {
    year: String(now.getFullYear()),
    month: MONTHS[now.getMonth() + 1],
  };
}

export function kpiSettingsFiltersReady(filters: {
  year: string;
  month: string;
  client: string;
}): boolean {
  return (
    Boolean(filters.year) &&
    filters.year !== "All" &&
    Boolean(filters.month) &&
    filters.month !== "All" &&
    Boolean(filters.client) &&
    filters.client !== "All"
  );
}
