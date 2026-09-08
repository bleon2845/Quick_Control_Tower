"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchCommercialStream, type CommercialStreamPhase } from "@/lib/fetchCommercialStream";
import { commercialDashboardQueryKey } from "@/lib/commercialQueryKeys";
import {
  apiGetCommercialCharts,
  apiGetCommercialMeta,
  apiGetCommercialSummary,
  apiGetCommercialTablesMeta,
  apiInvalidateCommercialCache,
} from "@/lib/api";
import type {
  CommercialDashboard,
  CommercialFilterState,
  CommercialMeta,
  CommercialZone,
} from "@/types/commercial";

const DEBOUNCE_MS = 450;
const STALE_TIME_MS = 60_000;

export type CommercialZoneTimestamps = Partial<Record<CommercialZone, number>>;

export function defaultCommercialFilters(meta?: CommercialMeta | null): CommercialFilterState {
  const def = meta?.defaultFilters;
  if (def) {
    return {
      open: def.open,
      closed: def.closed,
      prospectingFreq: def.prospectingFreq ?? "D",
    };
  }
  const now = new Date();
  const month = now.toLocaleString("en-US", { month: "long", timeZone: "America/Bogota" });
  const year = new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    timeZone: "America/Bogota",
  }).format(now);
  return {
    open: { year, month, day: "Todos", freq: "M", probability: "Todos" },
    closed: { year, month, day: "Todos", freq: "M" },
    prospectingFreq: "D",
  };
}

function mergeCommercialPayload(
  acc: Partial<CommercialDashboard>,
  event: string,
  payload: unknown,
): Partial<CommercialDashboard> {
  const p = payload as Record<string, unknown>;
  if (event === "summary" || event === "charts") {
    return { ...acc, ...(p as Partial<CommercialDashboard>) };
  }
  if (event === "tables_meta") {
    return {
      ...acc,
      priorityWorkMeta: p.priorityWorkMeta as CommercialDashboard["priorityWorkMeta"],
      businessLineOpenMeta: p.businessLineOpenMeta as CommercialDashboard["businessLineOpenMeta"],
      businessLineClosedMeta: p.businessLineClosedMeta as CommercialDashboard["businessLineClosedMeta"],
      wonAccountsMeta: p.wonAccountsMeta as CommercialDashboard["wonAccountsMeta"],
      lostAccountsMeta: p.lostAccountsMeta as CommercialDashboard["lostAccountsMeta"],
      openDetailMeta: p.openDetailMeta as CommercialDashboard["openDetailMeta"],
      closedDetailMeta: p.closedDetailMeta as CommercialDashboard["closedDetailMeta"],
    };
  }
  return acc;
}

export function useCommercialProgressiveDashboard(authenticated: boolean, authReady = true) {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<CommercialFilterState | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<CommercialFilterState | null>(null);
  const [phase, setPhase] = useState<CommercialStreamPhase>("idle");
  const [zoneTimestamps, setZoneTimestamps] = useState<CommercialZoneTimestamps>({});
  const [zoneRefreshing, setZoneRefreshing] = useState<CommercialZone | null>(null);

  const metaQuery = useQuery({
    queryKey: ["commercial", "meta"],
    enabled: authReady && authenticated,
    queryFn: () => apiGetCommercialMeta(),
    staleTime: 120_000,
  });

  const meta = metaQuery.data ?? null;

  useEffect(() => {
    if (meta && filters === null) {
      const initial = defaultCommercialFilters(meta);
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
    () => (appliedFilters ? commercialDashboardQueryKey(appliedFilters) : ["commercial", "pending"]),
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

      return fetchCommercialStream<CommercialDashboard>({
        filters: appliedFilters,
        mergePayload: mergeCommercialPayload,
        signal,
        onProgress: (nextPhase, partial) => {
          setPhase(nextPhase);
          if (nextPhase === "summary" || nextPhase === "charts" || nextPhase === "tables_meta") {
            setZoneTimestamps((prev) => ({ ...prev, [nextPhase]: Date.now() }));
            queryClient.setQueryData(queryKey, partial as CommercialDashboard);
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

  const handleFilterChange = useCallback((next: Partial<CommercialFilterState>) => {
    setFilters((prev) => {
      if (!prev) return prev;
      return {
        open: { ...prev.open, ...(next.open ?? {}) },
        closed: { ...prev.closed, ...(next.closed ?? {}) },
        prospectingFreq: next.prospectingFreq ?? prev.prospectingFreq ?? "D",
      };
    });
  }, []);

  const refresh = useCallback(async () => {
    if (authenticated) await apiInvalidateCommercialCache();
    await queryClient.invalidateQueries({ queryKey: ["commercial"] });
  }, [authenticated, queryClient]);

  const refreshZone = useCallback(
    async (zone: CommercialZone | "all") => {
      if (!authenticated || !appliedFilters) return;
      if (zone === "all") {
        await refresh();
        return;
      }
      setZoneRefreshing(zone);
      try {
        let payload: Partial<CommercialDashboard>;
        if (zone === "summary") payload = await apiGetCommercialSummary(null, appliedFilters);
        else if (zone === "charts") payload = await apiGetCommercialCharts(null, appliedFilters);
        else payload = await apiGetCommercialTablesMeta(null, appliedFilters);

        const event = zone === "tables_meta" ? "tables_meta" : zone;
        queryClient.setQueryData(queryKey, (old: CommercialDashboard | undefined) => {
          const base = (old ?? {}) as Partial<CommercialDashboard>;
          return mergeCommercialPayload(base, event, payload) as CommercialDashboard;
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
    filters: filters ?? defaultCommercialFilters(meta),
    appliedFilters: appliedFilters ?? defaultCommercialFilters(meta),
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
