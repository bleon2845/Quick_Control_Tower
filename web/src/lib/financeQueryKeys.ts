import type { FinanceFilterState } from "@/types/finance";

export function financeDashboardQueryKey(filters: FinanceFilterState) {
  return [
    "finance",
    filters.year,
    filters.month,
    filters.businessLine,
    filters.bdm,
    filters.customer,
  ] as const;
}

export type FinanceZone = "summary" | "charts" | "tables_meta";
