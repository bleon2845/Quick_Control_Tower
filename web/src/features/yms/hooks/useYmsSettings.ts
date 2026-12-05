"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  addClosure,
  createDockSettings,
  getSiteSettings,
  importUsHolidays,
  previewUsHolidays,
  removeClosure,
  updateDockSettings,
  updateTolerances,
  updateWeeklyHours,
} from "@/features/yms/api/yms";
import type { UpdateTolerancesBody } from "@/features/yms/model/types";
import { ymsRetry } from "@/features/yms/model/retry";
import { ymsKeys } from "@/features/yms/query-keys";
import { useAuth } from "@/context/AuthContext";

function invalidateSite(queryClient: ReturnType<typeof useQueryClient>, siteId: number) {
  void queryClient.invalidateQueries({ queryKey: ymsKeys.settings(siteId) });
  void queryClient.invalidateQueries({ queryKey: ymsKeys.docks(siteId) });
  void queryClient.invalidateQueries({ queryKey: [...ymsKeys.all, "board", siteId] });
  void queryClient.invalidateQueries({ queryKey: [...ymsKeys.all, "slots", siteId] });
}

export function useSiteSettings(siteId: number | null) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.settings(siteId ?? 0),
    queryFn: ({ signal }) => getSiteSettings(siteId as number, signal),
    enabled: siteId != null && isAuthenticated && !isLoading,
    staleTime: 15_000,
    retry: ymsRetry,
  });
}

export function useUsHolidayPreview(siteId: number | null, year: number, enabled: boolean) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.usHolidays(siteId ?? 0, year),
    queryFn: ({ signal }) => previewUsHolidays(siteId as number, year, signal),
    enabled: enabled && siteId != null && isAuthenticated && !isLoading,
    staleTime: 60_000,
    retry: ymsRetry,
  });
}

export function useSettingsMutations(siteId: number | null) {
  const queryClient = useQueryClient();
  const onSuccess = () => {
    if (siteId != null) invalidateSite(queryClient, siteId);
  };

  return {
    weeklyHours: useMutation({
      mutationFn: (body: unknown) => updateWeeklyHours(siteId as number, body),
      onSuccess,
    }),
    tolerances: useMutation({
      mutationFn: (body: UpdateTolerancesBody) => updateTolerances(siteId as number, body),
      onSuccess,
    }),
    addClosure: useMutation({
      mutationFn: (body: unknown) => addClosure(siteId as number, body),
      onSuccess,
    }),
    removeClosure: useMutation({
      mutationFn: ({ closureId, body }: { closureId: number; body: unknown }) =>
        removeClosure(siteId as number, closureId, body),
      onSuccess,
    }),
    importHolidays: useMutation({
      mutationFn: (body: unknown) => importUsHolidays(siteId as number, body),
      onSuccess,
    }),
    createDock: useMutation({
      mutationFn: (body: unknown) => createDockSettings(siteId as number, body),
      onSuccess,
    }),
    updateDock: useMutation({
      mutationFn: ({ dockId, body }: { dockId: number; body: unknown }) =>
        updateDockSettings(siteId as number, dockId, body),
      onSuccess,
    }),
  };
}

