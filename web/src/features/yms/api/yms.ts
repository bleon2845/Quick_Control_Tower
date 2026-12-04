import { resolveApiBaseUrl } from "@/lib/apiBase";
import type {
  AppointmentCreated,
  AppointmentDetail,
  AvailableSlot,
  CreateAppointmentBody,
  DockBoard,
  YmsClient,
  YmsDock,
  YmsSite,
} from "@/features/yms/model/types";
import { YmsApiError } from "@/features/yms/model/types";

const BASE = () => `${resolveApiBaseUrl()}/api/yms`;

async function parseError(response: Response): Promise<YmsApiError> {
  let detail = response.statusText || "Request failed";
  let code: string | null = null;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    } else if (body.detail && typeof body.detail === "object") {
      const obj = body.detail as { message?: string; code?: string; detail?: string };
      code = typeof obj.code === "string" ? obj.code : null;
      detail =
        (typeof obj.message === "string" && obj.message) ||
        (typeof obj.detail === "string" && obj.detail) ||
        detail;
    } else if (Array.isArray(body.detail)) {
      detail = body.detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            return String((item as { msg: string }).msg);
          }
          return String(item);
        })
        .join("; ");
    }
  } catch {
    // keep statusText
  }
  if (response.status === 503) {
    detail = "Yard & Docks is not available yet.";
  }
  return new YmsApiError(response.status, detail, code);
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${BASE()}${path}`, {
    credentials: "include",
    cache: "no-store",
    signal,
  });
  if (!response.ok) throw await parseError(response);
  return response.json() as Promise<T>;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${BASE()}${path}`, {
    method: "POST",
    credentials: "include",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw await parseError(response);
  return response.json() as Promise<T>;
}

export function getSites(signal?: AbortSignal): Promise<YmsSite[]> {
  return getJson<YmsSite[]>("/sites", signal);
}

export function getClients(signal?: AbortSignal): Promise<YmsClient[]> {
  return getJson<YmsClient[]>("/clients", signal);
}

export function getDocks(siteId: number, signal?: AbortSignal): Promise<YmsDock[]> {
  return getJson<YmsDock[]>(`/sites/${siteId}/docks`, signal);
}

export function getDockBoard(
  siteId: number,
  day: string,
  signal?: AbortSignal,
): Promise<DockBoard> {
  const params = new URLSearchParams({ site_id: String(siteId), date: day });
  return getJson<DockBoard>(`/board?${params}`, signal);
}

export function getAvailableSlots(
  siteId: number,
  day: string,
  durationMinutes: number,
  signal?: AbortSignal,
): Promise<AvailableSlot[]> {
  const params = new URLSearchParams({
    site_id: String(siteId),
    date: day,
    duration_minutes: String(durationMinutes),
  });
  return getJson<AvailableSlot[]>(`/slots?${params}`, signal);
}

export function getAppointment(number: string, signal?: AbortSignal): Promise<AppointmentDetail> {
  return getJson<AppointmentDetail>(`/appointments/${encodeURIComponent(number)}`, signal);
}

export function createRequest(body: CreateAppointmentBody): Promise<AppointmentCreated> {
  return postJson<AppointmentCreated>("/requests", body);
}

export function createAppointment(body: CreateAppointmentBody): Promise<AppointmentCreated> {
  return postJson<AppointmentCreated>("/appointments", body);
}
