"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createRequest,
  fetchMe,
  getAppointment,
  getAvailableEnds,
  getAvailableSlots,
  getClients,
  getDockBoard,
  getDocks,
  getSites,
  updateDriver,
} from "@/features/yms/api/yms";
import { ymsRetry } from "@/features/yms/model/retry";
import type { CreateAppointmentBody, UpdateDriverBody } from "@/features/yms/model/types";
import { ymsKeys } from "@/features/yms/query-keys";
import { useAuth } from "@/context/AuthContext";

export function useSites() {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.sites(),
    queryFn: ({ signal }) => getSites(signal),
    enabled: isAuthenticated && !isLoading,
    staleTime: 60_000,
    retry: ymsRetry,
  });
}

export function useClients(enabled = true) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.clients(),
    queryFn: ({ signal }) => getClients(signal),
    enabled: enabled && isAuthenticated && !isLoading,
    staleTime: 60_000,
    retry: ymsRetry,
  });
}

/** Identidad YMS del usuario: indica si es cliente y cuál. */
export function useYmsMe() {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.me(),
    queryFn: ({ signal }) => fetchMe(signal),
    enabled: isAuthenticated && !isLoading,
    staleTime: 5 * 60_000,
    retry: ymsRetry,
  });
}

export function useDocks(siteId: number | null, enabled = true) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.docks(siteId ?? 0),
    queryFn: ({ signal }) => getDocks(siteId as number, signal),
    enabled: enabled && siteId != null && isAuthenticated && !isLoading,
    staleTime: 60_000,
    retry: ymsRetry,
  });
}

export function useDockBoard(siteId: number | null, day: string | null) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.board(siteId ?? 0, day ?? ""),
    queryFn: ({ signal }) => getDockBoard(siteId as number, day as string, signal),
    enabled: siteId != null && Boolean(day) && isAuthenticated && !isLoading,
    staleTime: 15_000,
    refetchInterval: 30_000,
    retry: ymsRetry,
  });
}

export function useAvailableSlots(
  siteId: number | null,
  day: string | null,
  durationMinutes: number,
  enabled = true,
) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.slots(siteId ?? 0, day ?? "", durationMinutes),
    queryFn: ({ signal }) =>
      getAvailableSlots(siteId as number, day as string, durationMinutes, signal),
    enabled:
      enabled &&
      siteId != null &&
      Boolean(day) &&
      durationMinutes >= 15 &&
      isAuthenticated &&
      !isLoading,
    staleTime: 15_000,
    retry: ymsRetry,
  });
}

/** Fines válidos (ISO) para el inicio elegido. */
export function useAvailableEnds(
  siteId: number | null,
  day: string | null,
  startAt: string | null,
) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.ends(siteId ?? 0, day ?? "", startAt ?? ""),
    queryFn: ({ signal }) =>
      getAvailableEnds(siteId as number, day as string, startAt as string, signal),
    enabled: siteId != null && Boolean(day) && Boolean(startAt) && isAuthenticated && !isLoading,
    staleTime: 15_000,
    retry: ymsRetry,
  });
}

export function useAppointment(number: string | null) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.appointment(number ?? ""),
    queryFn: ({ signal }) => getAppointment(number as string, signal),
    enabled: Boolean(number) && isAuthenticated && !isLoading,
    staleTime: 15_000,
    retry: ymsRetry,
  });
}

export function useCreateRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateAppointmentBody) => createRequest(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ymsKeys.all });
    },
  });
}

export function useUpdateDriver(number: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateDriverBody) => updateDriver(number, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ymsKeys.all });
    },
  });
}
