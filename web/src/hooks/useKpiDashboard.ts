"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { KpiFilterState } from "@/types/kpi";

const DEBOUNCE_MS = 450;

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

type UseKpiDashboardOptions<T> = {
  authenticated: boolean;
  authReady?: boolean;
  initialFilters: KpiFilterState;
  fetchDashboard: (filters: KpiFilterState, signal: AbortSignal) => Promise<T>;
  onInvalidateCache?: () => Promise<void>;
};

export function useKpiDashboard<T>({
  authenticated,
  authReady = true,
  initialFilters,
  fetchDashboard,
  onInvalidateCache,
}: UseKpiDashboardOptions<T>) {
  const [filters, setFilters] = useState<KpiFilterState>(initialFilters);
  const [appliedFilters, setAppliedFilters] = useState<KpiFilterState>(initialFilters);
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestId = useRef(0);

  useEffect(() => {
    const timer = window.setTimeout(() => setAppliedFilters(filters), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [filters]);

  useEffect(() => {
    if (!authReady) return;

    if (!authenticated) {
      setLoading(false);
      setRefreshing(false);
      setError("Not authenticated. Sign in to load this dashboard.");
      return;
    }

    const id = ++requestId.current;
    const controller = new AbortController();
    const hasData = data !== null;

    if (hasData) setRefreshing(true);
    else setLoading(true);
    setError(null);

    fetchDashboard(appliedFilters, controller.signal)
      .then((res) => {
        if (id !== requestId.current) return;
        setData(res);
      })
      .catch((e) => {
        if (id !== requestId.current) return;
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Failed to load dashboard");
      })
      .finally(() => {
        if (id !== requestId.current) return;
        setLoading(false);
        setRefreshing(false);
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- data intentionally excluded to avoid refetch loops
  }, [authenticated, authReady, appliedFilters, fetchDashboard]);

  const handleFilterChange = useCallback((next: Partial<KpiFilterState>) => {
    setFilters((prev) => ({ ...prev, ...next }));
  }, []);

  const refresh = useCallback(async () => {
    if (onInvalidateCache) {
      await onInvalidateCache();
    }
    setAppliedFilters({ ...filters });
  }, [onInvalidateCache, filters]);

  return {
    filters,
    setFilters,
    appliedFilters,
    data,
    loading,
    refreshing,
    error,
    handleFilterChange,
    refresh,
  };
}
