import type { CommercialFilterState } from "@/types/commercial";

export function commercialDashboardQueryKey(filters: CommercialFilterState) {
  return [
    "commercial",
    filters.open.year,
    filters.open.month,
    filters.open.day,
    filters.open.freq,
    filters.closed.year,
    filters.closed.month,
    filters.closed.day,
    filters.closed.freq,
  ] as const;
}

export type CommercialZone = "summary" | "charts" | "tables_meta";
