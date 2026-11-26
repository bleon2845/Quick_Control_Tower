import { resolveApiBaseUrl } from "@/lib/apiBase";
import type { ReceivingDashboard } from "@/features/warehouse/model/dashboard";
import type { ReceivingBoard } from "@/features/warehouse/model/receiving";

export async function getReceivingBoard(signal?: AbortSignal): Promise<ReceivingBoard> {
  return getJson<ReceivingBoard>("/api/warehouse/receiving", signal);
}

export async function getReceivingDashboard(signal?: AbortSignal): Promise<ReceivingDashboard> {
  return getJson<ReceivingDashboard>("/api/warehouse/receiving/dashboard", signal);
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${resolveApiBaseUrl()}${path}`, {
    credentials: "include",
    cache: "no-store",
    signal,
  });
  if (!response.ok) {
    throw new Error("receiving-load-failed");
  }
  return response.json() as Promise<T>;
}
