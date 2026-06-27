import type { KpiFilterState } from "@/types/kpi";

export type KpiDataset = "inbound" | "outbound";
export type KpiZone = "summary" | "charts" | "tables_meta";

export function kpiDashboardQueryKey(
  dataset: KpiDataset,
  filters: KpiFilterState,
  extra?: Record<string, string>,
) {
  return [
    "kpi",
    dataset,
    filters.year,
    filters.month,
    filters.period,
    filters.client,
    extra?.tab ?? "",
  ] as const;
}

export function filtersHash(filters: KpiFilterState): string {
  return `${filters.year}|${filters.month}|${filters.period}|${filters.client}`;
}
