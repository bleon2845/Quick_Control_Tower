import { resolveApiBaseUrl } from "@/lib/api";
import type { WarehouseLocationCatalog, WarehouseOccupancy } from "./types";

async function readError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    if (typeof data.detail === "string" && data.detail.trim()) return data.detail;
  } catch {
    return `Request failed (${res.status})`;
  }
  return `Request failed (${res.status})`;
}

export async function fetchWarehouseLocationCatalog(): Promise<WarehouseLocationCatalog> {
  const res = await fetch(`${resolveApiBaseUrl()}/api/warehouse/locations/`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await readError(res));
  return res.json() as Promise<WarehouseLocationCatalog>;
}

export async function fetchWarehouseOccupancy(): Promise<WarehouseOccupancy> {
  const res = await fetch(`${resolveApiBaseUrl()}/api/warehouse/locations/occupancy`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await readError(res));
  return res.json() as Promise<WarehouseOccupancy>;
}

export async function syncWarehouseLocationCatalog(): Promise<WarehouseLocationCatalog> {
  const res = await fetch(`${resolveApiBaseUrl()}/api/warehouse/locations/sync`, {
    method: "POST",
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await readError(res));
  return res.json() as Promise<WarehouseLocationCatalog>;
}
