import type { BrokerageFilterState } from "@/types/brokerage";

export function brokerageDashboardQueryKey(filters: BrokerageFilterState) {
  return ["brokerage", "dashboard", filters] as const;
}
