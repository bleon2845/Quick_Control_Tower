import type { BrokerageFilterState } from "@/types/brokerage";
import { resolveApiBaseUrl } from "@/lib/apiBase";

export function brokerageQueryParams(
  filters: BrokerageFilterState,
  extra?: Record<string, string>,
): Record<string, string> {
  return {
    mode: filters.mode,
    comercial: filters.comercial,
    client: filters.client,
    bdm: filters.bdm,
    assignedBdm: filters.assignedBdm,
    transitStatus: filters.transitStatus,
    year: String(filters.year),
    month: String(filters.month),
    ...extra,
  };
}

export function brokerageQuery(filters: BrokerageFilterState, extra?: Record<string, string>): string {
  return new URLSearchParams(brokerageQueryParams(filters, extra)).toString();
}

export function brokerageStreamUrl(filters: BrokerageFilterState): string {
  const params = new URLSearchParams(brokerageQueryParams(filters));
  const base = resolveApiBaseUrl();
  return `${base}/api/brokerage/stream?${params.toString()}`;
}
