import type { CommercialFilterState } from "@/types/commercial";

export function commercialStreamUrl(filters: CommercialFilterState): string {
  const params = new URLSearchParams(commercialQueryParams(filters));
  const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  return `${base}/api/commercial/stream?${params.toString()}`;
}

export function commercialQueryParams(
  filters: CommercialFilterState,
  extra?: Record<string, string>,
): Record<string, string> {
  return {
    openYear: filters.open.year,
    openMonth: filters.open.month,
    openDay: filters.open.day,
    openFreq: filters.open.freq,
    closedYear: filters.closed.year,
    closedMonth: filters.closed.month,
    closedDay: filters.closed.day,
    closedFreq: filters.closed.freq,
    ...extra,
  };
}

export function commercialQuery(filters: CommercialFilterState, extra?: Record<string, string>): string {
  return new URLSearchParams(commercialQueryParams(filters, extra)).toString();
}
