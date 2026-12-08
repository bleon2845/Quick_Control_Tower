import { resolveApiBaseUrl } from "@/lib/apiBase";
import type {
  AppointmentDirection,
  ApproveAppointmentBody,
  AppointmentCreated,
  AppointmentDetail,
  AvailableSlot,
  CheckInAppointmentBody,
  CompleteAppointmentBody,
  CreateAppointmentBody,
  DockInAppointmentBody,
  DockOption,
  DockOptionsParams,
  DockBoard,
  ModifyAppointmentBody,
  ReasonAppointmentBody,
  ReasonCode,
  RescheduleAppointmentBody,
  SettingsSaved,
  SiteSettings,
  UpdateDriverBody,
  UpdateTolerancesBody,
  YmsMe,
  UsHolidayPreview,
  YmsClient,
  YmsDock,
  YmsSite,
} from "@/features/yms/model/types";
import { YmsApiError } from "@/features/yms/model/types";

const BASE = () => `${resolveApiBaseUrl()}/api/yms`;

async function parseError(response: Response): Promise<YmsApiError> {
  let detail = response.statusText || "Request failed";
  let code: string | null = null;
  let numbers: string[] = [];
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    } else if (body.detail && typeof body.detail === "object") {
      const obj = body.detail as {
        message?: string;
        code?: string;
        detail?: string;
        numbers?: unknown;
      };
      code = typeof obj.code === "string" ? obj.code : null;
      detail =
        (typeof obj.message === "string" && obj.message) ||
        (typeof obj.detail === "string" && obj.detail) ||
        detail;
      if (Array.isArray(obj.numbers)) {
        numbers = obj.numbers.map(String);
      }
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
  return new YmsApiError(response.status, detail, code, numbers);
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

async function sendJson<T>(method: string, path: string, body: unknown): Promise<T> {
  const response = await fetch(`${BASE()}${path}`, {
    method,
    credentials: "include",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw await parseError(response);
  return response.json() as Promise<T>;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  return sendJson<T>("POST", path, body);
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
  direction: AppointmentDirection,
  signal?: AbortSignal,
): Promise<AvailableSlot[]> {
  const params = new URLSearchParams({
    site_id: String(siteId),
    date: day,
    duration_minutes: String(durationMinutes),
    direction,
  });
  return getJson<AvailableSlot[]>(`/slots?${params}`, signal);
}

/** Devuelve los fines válidos (ISO) para un inicio dado. */
export async function getAvailableEnds(
  siteId: number,
  day: string,
  startAt: string,
  direction: AppointmentDirection,
  signal?: AbortSignal,
): Promise<string[]> {
  const params = new URLSearchParams({
    site_id: String(siteId),
    date: day,
    start_at: startAt,
    direction,
  });
  const rows = await getJson<(string | { end_at: string })[]>(`/slots/ends?${params}`, signal);
  return rows.map((row) => (typeof row === "string" ? row : row.end_at));
}

export function fetchMe(signal?: AbortSignal): Promise<YmsMe> {
  return getJson<YmsMe>("/me", signal);
}

export function updateDriver(number: string, body: UpdateDriverBody): Promise<AppointmentDetail> {
  return sendJson<AppointmentDetail>(
    "PATCH",
    `/appointments/${encodeURIComponent(number)}/driver`,
    body,
  );
}

export function getAppointment(number: string, signal?: AbortSignal): Promise<AppointmentDetail> {
  return getJson<AppointmentDetail>(`/appointments/${encodeURIComponent(number)}`, signal);
}

export function getDockOptions(
  number: string,
  opts: DockOptionsParams = {},
): Promise<DockOption[]> {
  const params = new URLSearchParams();
  if (opts.startAt) params.set("start_at", opts.startAt);
  if (opts.durationMinutes != null) {
    params.set("duration_minutes", String(opts.durationMinutes));
  }
  if (opts.purpose && opts.purpose !== "schedule") {
    params.set("purpose", opts.purpose);
  }
  const query = params.size > 0 ? `?${params}` : "";
  return getJson<DockOption[]>(
    `/appointments/${encodeURIComponent(number)}/dock-options${query}`,
    opts.signal,
  );
}

export function getReasonCodes(action: string, signal?: AbortSignal): Promise<ReasonCode[]> {
  return getJson<ReasonCode[]>(`/reason-codes?action=${encodeURIComponent(action)}`, signal);
}

export function approveAppointment(
  number: string,
  body: ApproveAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/approve`,
    body,
  );
}

export function rejectAppointment(
  number: string,
  body: ReasonAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/reject`,
    body,
  );
}

export function cancelAppointment(
  number: string,
  body: ReasonAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/cancel`,
    body,
  );
}

export function rescheduleAppointment(
  number: string,
  body: RescheduleAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/reschedule`,
    body,
  );
}

export function modifyAppointment(
  number: string,
  body: ModifyAppointmentBody,
): Promise<AppointmentDetail> {
  return sendJson<AppointmentDetail>(
    "PATCH",
    `/appointments/${encodeURIComponent(number)}`,
    body,
  );
}

export function checkInAppointment(
  number: string,
  body: CheckInAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/check-in`,
    body,
  );
}

export function dockInAppointment(
  number: string,
  body: DockInAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/dock-in`,
    body,
  );
}

export function completeAppointment(
  number: string,
  body: CompleteAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/complete`,
    body,
  );
}

export function markNoShowAppointment(
  number: string,
  body: ReasonAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/no-show`,
    body,
  );
}

export function revertAppointment(
  number: string,
  body: ReasonAppointmentBody,
): Promise<AppointmentDetail> {
  return postJson<AppointmentDetail>(
    `/appointments/${encodeURIComponent(number)}/revert`,
    body,
  );
}

export function createRequest(body: CreateAppointmentBody): Promise<AppointmentCreated> {
  return postJson<AppointmentCreated>("/requests", body);
}

export function getSiteSettings(siteId: number, signal?: AbortSignal): Promise<SiteSettings> {
  return getJson<SiteSettings>(`/sites/${siteId}/settings`, signal);
}

export function previewUsHolidays(
  siteId: number,
  year: number,
  signal?: AbortSignal,
): Promise<UsHolidayPreview[]> {
  return getJson<UsHolidayPreview[]>(
    `/sites/${siteId}/settings/us-holidays?year=${year}`,
    signal,
  );
}

export function updateWeeklyHours(siteId: number, body: unknown): Promise<SettingsSaved> {
  return sendJson<SettingsSaved>("PUT", `/sites/${siteId}/settings/weekly-hours`, body);
}

export function updateTolerances(siteId: number, body: UpdateTolerancesBody): Promise<SettingsSaved> {
  return sendJson<SettingsSaved>("PUT", `/sites/${siteId}/settings/tolerances`, body);
}

export function addClosure(siteId: number, body: unknown): Promise<SettingsSaved> {
  return postJson<SettingsSaved>(`/sites/${siteId}/settings/closures`, body);
}

export function removeClosure(
  siteId: number,
  closureId: number,
  body: unknown,
): Promise<SettingsSaved> {
  return sendJson<SettingsSaved>(
    "DELETE",
    `/sites/${siteId}/settings/closures/${closureId}`,
    body,
  );
}

export function importUsHolidays(siteId: number, body: unknown): Promise<SettingsSaved> {
  return postJson<SettingsSaved>(`/sites/${siteId}/settings/us-holidays`, body);
}

export function createDockSettings(siteId: number, body: unknown): Promise<SettingsSaved> {
  return postJson<SettingsSaved>(`/sites/${siteId}/settings/docks`, body);
}

export function updateDockSettings(
  siteId: number,
  dockId: number,
  body: unknown,
): Promise<SettingsSaved> {
  return sendJson<SettingsSaved>("PATCH", `/sites/${siteId}/settings/docks/${dockId}`, body);
}
