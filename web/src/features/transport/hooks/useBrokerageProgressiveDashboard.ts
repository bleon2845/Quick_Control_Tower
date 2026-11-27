"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchBrokerageStream, type BrokerageStreamPhase } from "@/lib/fetchBrokerageStream";
import { brokerageDashboardQueryKey } from "@/lib/brokerageQueryKeys";
import { apiGetBrokerageMeta, apiInvalidateBrokerageCache } from "@/lib/api";
import type {
  BrokerageDashboard,
  BrokerageFilterState,
  BrokerageMeta,
  BrokerageZone,
} from "@/types/brokerage";

const DEBOUNCE_MS = 350;
const STALE_TIME_MS = 60_000;

export type BrokerageZoneTimestamps = Partial<Record<BrokerageZone, number>>;

export function defaultBrokerageFilters(meta?: BrokerageMeta | null): BrokerageFilterState {
  const now = new Date();
  const base = meta?.defaultFilters;
  return {
    mode: base?.mode ?? "ALL",
    comercial: base?.comercial ?? "ALL",
    client: base?.client ?? "ALL",
    bdm: base?.bdm ?? "ALL",
    assignedBdm: base?.assignedBdm ?? "ALL",
    transitStatus: base?.transitStatus ?? "ALL",
    year: base?.year && base.year > 0 ? base.year : now.getFullYear(),
    month: base?.month && base.month >= 1 && base.month <= 12 ? base.month : now.getMonth() + 1,
  };
}

function mergeBrokeragePayload(
  acc: Partial<BrokerageDashboard>,
  event: string,
  payload: unknown,
): Partial<BrokerageDashboard> {
  if (event === "summary") {
    return { ...acc, summary: payload as BrokerageDashboard["summary"] };
  }
  if (event === "charts") {
    return { ...acc, charts: payload as BrokerageDashboard["charts"] };
  }
  if (event === "tables") {
    return { ...acc, tables: payload as BrokerageDashboard["tables"] };
  }
  return acc;
}

export function useBrokerageProgressiveDashboard(authenticated: boolean, authReady = true) {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<BrokerageFilterState | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<BrokerageFilterState | null>(null);
  const [phase, setPhase] = useState<BrokerageStreamPhase>("idle");
  const [zoneTimestamps, setZoneTimestamps] = useState<BrokerageZoneTimestamps>({});

  const metaQuery = useQuery({
    queryKey: ["brokerage", "meta"],
    enabled: authReady && authenticated,
    queryFn: () => apiGetBrokerageMeta(),
    staleTime: 120_000,
  });

  const meta = metaQuery.data ?? null;

  useEffect(() => {
    if (meta && filters === null) {
      const initial = defaultBrokerageFilters(meta);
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
    () => (appliedFilters ? brokerageDashboardQueryKey(appliedFilters) : ["brokerage", "pending"]),
    [appliedFilters],
  );

  const enabled = authReady && authenticated && appliedFilters !== null;

  const dashboardQuery = useQuery({
    queryKey,
    enabled,
    staleTime: STALE_TIME_MS,
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      if (!appliedFilters) throw new Error("Missing filters");
      setPhase("summary");
      const result = await fetchBrokerageStream({
        filters: appliedFilters,
        mergePayload: mergeBrokeragePayload,
        signal,
        onProgress: (nextPhase) => {
          setPhase(nextPhase);
          if (nextPhase === "summary" || nextPhase === "charts" || nextPhase === "tables") {
            setZoneTimestamps((prev) => ({ ...prev, [nextPhase]: Date.now() }));
          }
        },
      });
      setPhase("done");
      return result;
    },
  });

  const handleFilterChange = useCallback((patch: Partial<BrokerageFilterState>) => {
    setFilters((prev) => (prev ? { ...prev, ...patch } : prev));
  }, []);

  const refresh = useCallback(async () => {
    await apiInvalidateBrokerageCache();
    await queryClient.invalidateQueries({ queryKey: ["brokerage"] });
  }, [queryClient]);

  return {
    meta,
    filters,
    appliedFilters,
    data: dashboardQuery.data ?? null,
    loading: dashboardQuery.isLoading || metaQuery.isLoading,
    refreshing: dashboardQuery.isFetching && !dashboardQuery.isLoading,
    phase,
    error: (dashboardQuery.error || metaQuery.error)?.message ?? null,
    handleFilterChange,
    refresh,
    zoneTimestamps,
    dataUpdatedAt: dashboardQuery.dataUpdatedAt,
  };
}
