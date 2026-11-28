"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchFinanceStream, type FinanceStreamPhase } from "@/lib/fetchFinanceStream";
import { financeDashboardQueryKey } from "@/lib/financeQueryKeys";
import {
  apiGetFinanceCharts,
  apiGetFinanceMeta,
  apiGetFinanceSummary,
  apiGetFinanceTablesMeta,
  apiInvalidateFinanceCache,
} from "@/lib/api";
import type { FinanceDashboard, FinanceFilterState, FinanceMeta, FinanceZone } from "@/types/finance";

const DEBOUNCE_MS = 450;
const STALE_TIME_MS = 60_000;

export type FinanceZoneTimestamps = Partial<Record<FinanceZone, number>>;

export function defaultFinanceFilters(meta?: FinanceMeta | null): FinanceFilterState {
  const def = meta?.defaultPeriod;
  return {
    year: def?.year ?? new Date().getFullYear(),
    month: def?.month ?? new Date().getMonth() + 1,
    businessLine: "All",
    bdm: "All",
    customer: "All",
    warehouseClient: "All",
  };
}

function mergeFinancePayload(
  acc: Partial<FinanceDashboard>,
  event: string,
  payload: unknown,
): Partial<FinanceDashboard> {
  const p = payload as Record<string, unknown>;
  if (event === "summary") return { ...acc, ...(p as Partial<FinanceDashboard>) };
  if (event === "charts") return { ...acc, ...(p as Partial<FinanceDashboard>) };
  if (event === "tables_meta") {
    return {
      ...acc,
      quotesMeta: p.quotesMeta as FinanceDashboard["quotesMeta"],
      customersMeta: p.customersMeta as FinanceDashboard["customersMeta"],
      commercialYtdMeta: p.commercialYtdMeta as FinanceDashboard["commercialYtdMeta"],
      newCustomerYtdMeta: p.newCustomerYtdMeta as FinanceDashboard["newCustomerYtdMeta"],
      newCustomerDetailMeta: p.newCustomerDetailMeta as FinanceDashboard["newCustomerDetailMeta"],
      pendingReviewMeta: p.pendingReviewMeta as FinanceDashboard["pendingReviewMeta"],
      momCustomersMeta: p.momCustomersMeta as FinanceDashboard["momCustomersMeta"],
      inactiveCustomersMeta: p.inactiveCustomersMeta as FinanceDashboard["inactiveCustomersMeta"],
      missingBdmMeta: p.missingBdmMeta as FinanceDashboard["missingBdmMeta"],
      negativeIncomeMeta: p.negativeIncomeMeta as FinanceDashboard["negativeIncomeMeta"],
      warehouseAsnPalletsMeta: p.warehouseAsnPalletsMeta as FinanceDashboard["warehouseAsnPalletsMeta"],
      warehouseStorageLocationsMeta: p.warehouseStorageLocationsMeta as FinanceDashboard["warehouseStorageLocationsMeta"],
      alertCount: typeof p.alertCount === "number" ? p.alertCount : undefined,
    };
  }
  return acc;
}

export function useFinanceProgressiveDashboard(authenticated: boolean, authReady = true) {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<FinanceFilterState | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<FinanceFilterState | null>(null);
  const [phase, setPhase] = useState<FinanceStreamPhase>("idle");
  const [zoneTimestamps, setZoneTimestamps] = useState<FinanceZoneTimestamps>({});
  const [zoneRefreshing, setZoneRefreshing] = useState<FinanceZone | null>(null);

  const metaQuery = useQuery({
    queryKey: ["finance", "meta"],
    enabled: authReady && authenticated,
    queryFn: () => apiGetFinanceMeta(),
    staleTime: 120_000,
  });

  const meta = metaQuery.data ?? null;

  useEffect(() => {
    if (meta && filters === null) {
      const initial = defaultFinanceFilters(meta);
      setFilters(initial);
      setAppliedFilters(initial);
    }
  }, [meta, filters]);

  useEffect(() => {
    if (!filters) return;
    const timer = window.setTimeout(() => setAppliedFilters(filters), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [filters]);

  const queryKey = useMemo(
    () => (appliedFilters ? financeDashboardQueryKey(appliedFilters) : ["finance", "pending"]),
    [appliedFilters],
  );

  const enabled = authReady && authenticated && appliedFilters !== null;

  const dashboardQuery = useQuery({
    queryKey,
    enabled,
    staleTime: STALE_TIME_MS,
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      if (!authenticated || !appliedFilters) throw new Error("Not authenticated");
      setPhase("summary");

      return fetchFinanceStream<FinanceDashboard>({
        filters: appliedFilters,
        mergePayload: mergeFinancePayload,
        signal,
        onProgress: (nextPhase, partial) => {
          setPhase(nextPhase);
          if (nextPhase === "summary" || nextPhase === "charts" || nextPhase === "tables_meta") {
            setZoneTimestamps((prev) => ({ ...prev, [nextPhase]: Date.now() }));
            queryClient.setQueryData(queryKey, partial as FinanceDashboard);
          }
        },
      });
    },
  });

  const data = dashboardQuery.data ?? null;
  const loading = enabled && dashboardQuery.isLoading && !dashboardQuery.isPlaceholderData;
  const refreshing = dashboardQuery.isFetching && !dashboardQuery.isLoading;
  const error =
    dashboardQuery.error instanceof Error
      ? dashboardQuery.error.message
      : metaQuery.error instanceof Error
        ? metaQuery.error.message
        : null;

  const handleFilterChange = useCallback((next: Partial<FinanceFilterState>) => {
    setFilters((prev) => (prev ? { ...prev, ...next } : prev));
  }, []);

  const refresh = useCallback(async () => {
    if (authenticated) await apiInvalidateFinanceCache();
    await queryClient.invalidateQueries({ queryKey: ["finance"] });
  }, [authenticated, queryClient]);

  const refreshZone = useCallback(
    async (zone: FinanceZone | "all") => {
      if (!authenticated || !appliedFilters) return;
      if (zone === "all") {
        await refresh();
        return;
      }
      setZoneRefreshing(zone);
      try {
        let payload: Partial<FinanceDashboard>;
        if (zone === "summary") payload = await apiGetFinanceSummary(null, appliedFilters);
        else if (zone === "charts") payload = await apiGetFinanceCharts(null, appliedFilters);
        else payload = await apiGetFinanceTablesMeta(null, appliedFilters);

        const event = zone === "tables_meta" ? "tables_meta" : zone;
        queryClient.setQueryData(queryKey, (old: FinanceDashboard | undefined) => {
          const base = (old ?? {}) as Partial<FinanceDashboard>;
          return mergeFinancePayload(base, event, payload) as FinanceDashboard;
        });
        setZoneTimestamps((prev) => ({ ...prev, [zone]: Date.now() }));
      } finally {
        setZoneRefreshing(null);
      }
    },
    [authenticated, appliedFilters, refresh, queryClient, queryKey],
  );

  return {
    meta,
    filters: filters ?? defaultFinanceFilters(meta),
    appliedFilters: appliedFilters ?? defaultFinanceFilters(meta),
    data,
    loading: loading || metaQuery.isLoading,
    refreshing,
    phase,
    error,
    handleFilterChange,
    refresh,
    refreshZone,
    zoneTimestamps,
    zoneRefreshing,
    dataUpdatedAt: dashboardQuery.dataUpdatedAt,
  };
}
