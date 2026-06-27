import type { FinanceFilterState } from "@/types/finance";

export function financeStreamUrl(filters: FinanceFilterState): string {
  const params = new URLSearchParams({
    year: String(filters.year),
    month: String(filters.month),
    businessLine: filters.businessLine,
    bdm: filters.bdm,
    customer: filters.customer,
  });
  const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  return `${base}/api/finance/stream?${params.toString()}`;
}

function financeQuery(filters: FinanceFilterState, extra?: Record<string, string>): string {
  const params = new URLSearchParams({
    year: String(filters.year),
    month: String(filters.month),
    businessLine: filters.businessLine,
    bdm: filters.bdm,
    customer: filters.customer,
    ...extra,
  });
  return params.toString();
}

export { financeQuery };
