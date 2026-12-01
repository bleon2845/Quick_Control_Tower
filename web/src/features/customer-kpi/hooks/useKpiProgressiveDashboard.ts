"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchKpiStream, type KpiStreamPhase } from "@/lib/fetchKpiStream";
import { kpiDashboardQueryKey, type KpiDataset, type KpiZone } from "@/features/customer-kpi/query-keys";
import {
  apiGetInboundCharts,
  apiGetInboundSummary,
  apiGetInboundTablesMeta,
  apiGetOutboundCharts,
  apiGetOutboundSummary,
  apiGetOutboundTablesMeta,
} from "@/features/customer-kpi/api";
import { currentKpiYearMonth } from "@/lib/kpiFormat";
import type { KpiFilterState } from "@/types/kpi";

const DEBOUNCE_MS = 450;
const STALE_TIME_MS = 60_000;

export function defaultKpiFilters(clientShortname?: string | null): KpiFilterState {
  const assigned =
    clientShortname && clientShortname.trim() ? clientShortname.trim().toUpperCase() : "All";
  return {
    year: "All",
    month: "All",
    period: "All",
    client: assigned,
    dataSource: "postgresql",
  };
}

export function defaultOutboundKpiFilters(clientShortname?: string | null): KpiFilterState {
  return {
    ...defaultKpiFilters(clientShortname),
    ...currentKpiYearMonth(),
  };
}

export type KpiZoneTimestamps = Partial<Record<KpiZone, number>>;

type UseKpiProgressiveOptions<T> = {
  authenticated: boolean;
  authReady?: boolean;
  initialFilters: KpiFilterState;
  dataset: KpiDataset;
  streamExtra?: Record<string, string>;
  mergePayload: (acc: Partial<T>, event: string, payload: unknown) => Partial<T>;
  onInvalidateCache?: () => Promise<void>;
};

export function useKpiProgressiveDashboard<T extends { empty?: boolean; error?: string }>({
  authenticated,
  authReady = true,
  initialFilters,
  dataset,
  streamExtra,
  mergePayload,
  onInvalidateCache,
}: UseKpiProgressiveOptions<T>) {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<KpiFilterState>(initialFilters);
  const [appliedFilters, setAppliedFilters] = useState<KpiFilterState>(initialFilters);
  const [phase, setPhase] = useState<KpiStreamPhase>("idle");
  const [zoneTimestamps, setZoneTimestamps] = useState<KpiZoneTimestamps>({});
  const [zoneRefreshing, setZoneRefreshing] = useState<KpiZone | null>(null);
  const [streamError, setStreamError] = useState<string | null>(null);
  const progressRef = useRef<Partial<T>>({});

  useEffect(() => {
    const timer = window.setTimeout(() => setAppliedFilters(filters), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [filters]);

  const queryKey = useMemo(
    () => kpiDashboardQueryKey(dataset, appliedFilters, streamExtra),
    [dataset, appliedFilters, streamExtra],
  );

  const enabled = authReady && authenticated;

  const query = useQuery({
    queryKey,
    enabled,
    staleTime: STALE_TIME_MS,
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      if (!authenticated) throw new Error("Not authenticated");
      setStreamError(null);
      progressRef.current = {};
      setPhase("summary");

      const result = await fetchKpiStream<T>({
        dataset,
        filters: appliedFilters,
        streamExtra,
        mergePayload,
        signal,
        onProgress: ({ phase: nextPhase, partial }) => {
          setPhase(nextPhase);
          progressRef.current = partial as Partial<T>;
          if (nextPhase === "summary" || nextPhase === "charts" || nextPhase === "tables_meta") {
            setZoneTimestamps((prev) => ({ ...prev, [nextPhase]: Date.now() }));
            queryClient.setQueryData(queryKey, partial as T);
          }
        },
      });

      setPhase("done");
      return result;
    },
  });

  const data = query.data ?? null;
  const loading = enabled && query.isLoading && !query.isPlaceholderData;
  const refreshing = query.isFetching && !query.isLoading;
  const error =
    streamError ??
    (query.error instanceof Error ? query.error.message : query.error ? String(query.error) : null);

  useEffect(() => {
    if (!enabled && !authReady) return;
    if (!authenticated) {
      setStreamError("Not authenticated. Sign in to load this dashboard.");
    }
  }, [enabled, authReady, authenticated]);

  const handleFilterChange = useCallback((next: Partial<KpiFilterState>) => {
    setFilters((prev) => ({ ...prev, ...next }));
  }, []);

  const refresh = useCallback(async () => {
    if (onInvalidateCache) await onInvalidateCache();
    await queryClient.invalidateQueries({ queryKey: ["kpi", dataset] });
  }, [onInvalidateCache, queryClient, dataset]);

  const refreshZone = useCallback(
    async (zone: KpiZone | "all") => {
      if (!authenticated) return;
      if (zone === "all") {
        await refresh();
        return;
      }

      setZoneRefreshing(zone);
      try {
        const tab = streamExtra?.tab as "total" | "normal" | "return" | undefined;
        let payload: unknown;

        if (dataset === "inbound") {
          if (zone === "summary") payload = await apiGetInboundSummary(null, appliedFilters);
          else if (zone === "charts")
            payload = await apiGetInboundCharts(null, appliedFilters, tab ?? "total");
          else payload = await apiGetInboundTablesMeta(null, appliedFilters, tab ?? "total");
        } else {
          if (zone === "summary") payload = await apiGetOutboundSummary(null, appliedFilters);
          else if (zone === "charts") payload = await apiGetOutboundCharts(null, appliedFilters);
          else payload = await apiGetOutboundTablesMeta(null, appliedFilters);
        }

        const event = zone === "tables_meta" ? "tables_meta" : zone;
        queryClient.setQueryData(queryKey, (old: T | undefined) => {
          const base = (old ?? {}) as Partial<T>;
          return mergePayload(base, event, payload) as T;
        });
        setZoneTimestamps((prev) => ({ ...prev, [zone]: Date.now() }));
      } finally {
        setZoneRefreshing(null);
      }
    },
    [authenticated, refresh, dataset, appliedFilters, streamExtra, queryClient, queryKey, mergePayload],
  );

  return {
    filters,
    appliedFilters,
    data,
    loading,
    refreshing,
    phase,
    error,
    handleFilterChange,
    refresh,
    refreshZone,
    zoneTimestamps,
    zoneRefreshing,
    dataUpdatedAt: query.dataUpdatedAt,
  };
}
