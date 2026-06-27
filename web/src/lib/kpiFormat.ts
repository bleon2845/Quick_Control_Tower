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

export const PERIODS = ["All", "Q1", "Q2", "Q3", "Q4"] as const;

export function yearOptions(): string[] {
  const current = new Date().getFullYear();
  return ["All", ...Array.from({ length: current + 2 - 2020 }, (_, i) => String(2020 + i))];
}
