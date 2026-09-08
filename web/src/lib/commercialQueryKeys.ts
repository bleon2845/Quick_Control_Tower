import type { CommercialFilterState } from "@/types/commercial";

export function commercialDashboardQueryKey(filters: CommercialFilterState) {
  return [
    "commercial",
    filters.open.year,
    filters.open.month,
    filters.open.day,
    filters.open.freq,
    filters.open.probability ?? "Todos",
    filters.closed.year,
    filters.closed.month,
    filters.closed.day,
    filters.closed.freq,
    filters.prospectingFreq ?? "D",
  ] as const;
}

export type CommercialZone = "summary" | "charts" | "tables_meta";
