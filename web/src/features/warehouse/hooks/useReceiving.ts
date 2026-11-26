"use client";

import { useQuery } from "@tanstack/react-query";
import { getReceivingBoard, getReceivingDashboard } from "@/features/warehouse/api/receiving";
import { receivingDashboardQueryKey, receivingQueryKey } from "@/features/warehouse/query-keys";
import { useAuth } from "@/context/AuthContext";

export function useReceiving() {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: receivingQueryKey,
    queryFn: ({ signal }) => getReceivingBoard(signal),
    enabled: isAuthenticated && !isLoading,
    staleTime: 60_000,
  });
}

export function useReceivingDashboard() {
  const { isAuthenticated, isLoading } = useAuth();
  return useQuery({
    queryKey: receivingDashboardQueryKey,
    queryFn: ({ signal }) => getReceivingDashboard(signal),
    enabled: isAuthenticated && !isLoading,
    staleTime: 60_000,
  });
}
