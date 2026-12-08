"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  approveAppointment,
  cancelAppointment,
  checkInAppointment,
  completeAppointment,
  createRequest,
  dockInAppointment,
  fetchMe,
  getAppointment,
  getAvailableEnds,
  getAvailableSlots,
  getClients,
  getDockBoard,
  getDockOptions,
  getDocks,
  getReasonCodes,
  getSites,
  markNoShowAppointment,
  modifyAppointment,
  rejectAppointment,
  rescheduleAppointment,
  revertAppointment,
  updateDriver,
} from "@/features/yms/api/yms";
import { ymsRetry } from "@/features/yms/model/retry";
import type {
  AppointmentDirection,
  ApproveAppointmentBody,
  CheckInAppointmentBody,
  CompleteAppointmentBody,
  CreateAppointmentBody,
  DockInAppointmentBody,
  DockOptionPurpose,
  ModifyAppointmentBody,
  ReasonAppointmentBody,
  RescheduleAppointmentBody,
  UpdateDriverBody,
} from "@/features/yms/model/types";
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
    placeholderData: keepPreviousData,
    retry: ymsRetry,
  });
}

export function useAvailableSlots(
  siteId: number | null,
  day: string | null,
  durationMinutes: number,
  direction: AppointmentDirection,
  enabled = true,
) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.slots(siteId ?? 0, day ?? "", durationMinutes, direction),
    queryFn: ({ signal }) =>
      getAvailableSlots(siteId as number, day as string, durationMinutes, direction, signal),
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
  direction: AppointmentDirection,
) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.ends(siteId ?? 0, day ?? "", startAt ?? "", direction),
    queryFn: ({ signal }) =>
      getAvailableEnds(siteId as number, day as string, startAt as string, direction, signal),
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

export function useDockOptions(
  number: string,
  opts: {
    startAt?: string;
    durationMinutes?: number;
    purpose?: DockOptionPurpose;
    enabled?: boolean;
  } = {},
) {
  const { isAuthenticated, isLoading } = useAuth();
  const purpose = opts.purpose ?? "schedule";
  return useQuery({
    queryKey: ymsKeys.dockOptions(number, opts.startAt, opts.durationMinutes, purpose),
    queryFn: ({ signal }) =>
      getDockOptions(number, {
        startAt: opts.startAt,
        durationMinutes: opts.durationMinutes,
        purpose,
        signal,
      }),
    enabled:
      (opts.enabled ?? true) && Boolean(number) && isAuthenticated && !isLoading,
    staleTime: 15_000,
    retry: ymsRetry,
  });
}

export function useReasonCodes(action: string) {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: ymsKeys.reasonCodes(action),
    queryFn: ({ signal }) => getReasonCodes(action, signal),
    enabled: Boolean(action) && isAuthenticated && !isLoading,
    staleTime: 5 * 60_000,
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
    mutationKey: [...ymsKeys.all, "action"],
    mutationFn: (body: UpdateDriverBody) => updateDriver(number, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ymsKeys.all }),
  });
}

function useYmsActionMutation<TBody>(
  mutationFn: (body: TBody) => Promise<unknown>,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationKey: [...ymsKeys.all, "action"],
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ymsKeys.all }),
  });
}

export function useApproveAppointment(number: string) {
  return useYmsActionMutation((body: ApproveAppointmentBody) =>
    approveAppointment(number, body),
  );
}

export function useRejectAppointment(number: string) {
  return useYmsActionMutation((body: ReasonAppointmentBody) =>
    rejectAppointment(number, body),
  );
}

export function useCancelAppointment(number: string) {
  return useYmsActionMutation((body: ReasonAppointmentBody) =>
    cancelAppointment(number, body),
  );
}

export function useRescheduleAppointment(number: string) {
  return useYmsActionMutation((body: RescheduleAppointmentBody) =>
    rescheduleAppointment(number, body),
  );
}

export function useModifyAppointment(number: string) {
  return useYmsActionMutation((body: ModifyAppointmentBody) =>
    modifyAppointment(number, body),
  );
}

export function useCheckInAppointment(number: string) {
  return useYmsActionMutation((body: CheckInAppointmentBody) =>
    checkInAppointment(number, body),
  );
}

export function useDockInAppointment(number: string) {
  return useYmsActionMutation((body: DockInAppointmentBody) =>
    dockInAppointment(number, body),
  );
}

export function useCompleteAppointment(number: string) {
  return useYmsActionMutation((body: CompleteAppointmentBody) =>
    completeAppointment(number, body),
  );
}

export function useMarkNoShowAppointment(number: string) {
  return useYmsActionMutation((body: ReasonAppointmentBody) =>
    markNoShowAppointment(number, body),
  );
}

export function useRevertAppointment(number: string) {
  return useYmsActionMutation((body: ReasonAppointmentBody) =>
    revertAppointment(number, body),
  );
}
