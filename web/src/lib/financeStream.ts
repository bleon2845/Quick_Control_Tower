import type { FinanceFilterState } from "@/types/finance";
import { resolveApiBaseUrl } from "@/lib/apiBase";

export function financeApiMode(): "default" | "snapshot" {
  const mode = process.env.NEXT_PUBLIC_FINANCE_API_MODE?.toLowerCase();
  return mode === "snapshot" ? "snapshot" : "default";
}

export function financeStreamUrl(filters: FinanceFilterState): string {
  const params = new URLSearchParams({
    year: String(filters.year),
    month: String(filters.month),
    businessLine: filters.businessLine,
    bdm: filters.bdm,
    customer: filters.customer,
  });
  const base = resolveApiBaseUrl();
  const path = financeApiMode() === "snapshot" ? "/api/finance/snapshot/stream" : "/api/finance/stream";
  return `${base}${path}?${params.toString()}`;
}

function financeQuery(filters: FinanceFilterState, extra?: Record<string, string>): string {
  const params = new URLSearchParams({
    year: String(filters.year),
    month: String(filters.month),
    businessLine: filters.businessLine,
    bdm: filters.bdm,
    customer: filters.customer,
    warehouseClient: filters.warehouseClient ?? "All",
    ...extra,
  });
  return params.toString();
}

export { financeQuery };
