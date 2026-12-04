"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createAppointment,
  createRequest,
  getAppointment,
  getAvailableSlots,
  getClients,
  getDockBoard,
  getDocks,
  getSites,
} from "@/features/yms/api/yms";
import type { CreateAppointmentBody } from "@/features/yms/model/types";
import { ymsKeys } from "@/features/yms/query-keys";
import { useAuth } from "@/context/AuthContext";

export function useSites() {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.sites(),
    queryFn: ({ signal }) => getSites(signal),
    enabled: isAuthenticated && !isLoading,
    staleTime: 60_000,
  });
}

export function useClients(enabled = true) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.clients(),
    queryFn: ({ signal }) => getClients(signal),
    enabled: enabled && isAuthenticated && !isLoading,
    staleTime: 60_000,
  });
}

export function useDocks(siteId: number | null, enabled = true) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.docks(siteId ?? 0),
    queryFn: ({ signal }) => getDocks(siteId as number, signal),
    enabled: enabled && siteId != null && isAuthenticated && !isLoading,
    staleTime: 60_000,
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
  });
}

export function useAppointment(number: string | null) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.appointment(number ?? ""),
    queryFn: ({ signal }) => getAppointment(number as string, signal),
    enabled: Boolean(number) && isAuthenticated && !isLoading,
    staleTime: 15_000,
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

export function useCreateAppointment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateAppointmentBody) => createAppointment(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ymsKeys.all });
    },
  });
}
