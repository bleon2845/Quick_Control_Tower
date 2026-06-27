const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

const API_UNREACHABLE =
  `Cannot reach API at ${API_URL}. Start the backend: uvicorn api.app.main:app --reload --port 8000`;

async function apiFetch(url: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new Error(API_UNREACHABLE);
  }
}

export interface Dashboard {
  id: number;
  dashboardKey: string;
  nameEs: string;
  nameEn: string;
  descriptionEs: string | null;
  descriptionEn: string | null;
  moduleKey: string;
}

export interface AuthUser {
  id: number;
  email: string;
  userType: "company" | "client";
  clientShortname: string | null;
  profile: {
    id: number;
    name: string;
    displayNameEs: string;
    displayNameEn: string;
    permissions: string[];
    userTypeScope: string;
  };
  dashboards: Dashboard[];
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data.detail === "string") return data.detail;
    if (typeof data.message === "string") return data.message;
    if (Array.isArray(data.detail)) return data.detail.map((d: { msg?: string }) => d.msg).join(", ");
    return "Request failed";
  } catch {
    return "Request failed";
  }
}

function authHeaders(token?: string | null): HeadersInit {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

export async function apiLogin(
  email: string,
  password: string,
  _lang: string,
): Promise<{ requires2FA: boolean; sessionToken: string; message: string; dev_code?: string | null }> {
  let res: Response;
  try {
    res = await apiFetch(`${API_URL}/api/auth/login`, {
      method: "POST",
      headers: authHeaders(),
      credentials: "include",
      body: JSON.stringify({ email, password }),
    });
  } catch (err) {
    if (err instanceof Error && err.message === API_UNREACHABLE) throw err;
    throw new Error(API_UNREACHABLE);
  }
  if (!res.ok) throw new Error(await parseError(res));
  const data = await res.json();
  return {
    requires2FA: true,
    sessionToken: data.sessionToken || data.pending_token,
    message: data.message,
    dev_code: data.dev_code ?? null,
  };
}

export async function apiVerify2FA(
  sessionToken: string,
  code: string,
  _lang: string,
): Promise<{ token: string; user: AuthUser }> {
  const res = await apiFetch(`${API_URL}/api/auth/verify-2fa`, {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify({ sessionToken, code }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetMe(token?: string | null): Promise<{ user: AuthUser }> {
  const res = await apiFetch(`${API_URL}/api/auth/me`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error("Session invalid");
  return res.json();
}

export async function apiLogout(token?: string | null): Promise<void> {
  await apiFetch(`${API_URL}/api/auth/logout`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetDashboards(
  token: string,
): Promise<{ dashboards: Dashboard[]; userType: string; clientShortname: string | null }> {
  const res = await apiFetch(`${API_URL}/api/dashboards`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load dashboards");
  return res.json();
}

function kpiQuery(
  filters: { year: string; month: string; period: string; client: string },
  extra?: Record<string, string>,
): string {
  const params = new URLSearchParams({
    year: filters.year,
    month: filters.month,
    period: filters.period,
    client: filters.client,
    ...extra,
  });
  return params.toString();
}

export async function apiInvalidateKpiCache(
  token: string,
  dataset?: "inbound" | "outbound",
): Promise<void> {
  const qs = dataset ? `?dataset=${dataset}` : "";
  await apiFetch(`${API_URL}/api/kpi/cache/invalidate${qs}`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetKpiMetrics(token: string): Promise<Record<string, unknown>> {
  const res = await apiFetch(`${API_URL}/api/kpi/metrics`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundSummary(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").InboundDashboard>> {
  const res = await apiFetch(`${API_URL}/api/kpi/inbound/summary?${kpiQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundCharts(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  tab: "total" | "normal" | "return" = "total",
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").InboundDashboard>> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/inbound/charts?${kpiQuery(filters, { tab })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundTablesMeta(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  tab: "total" | "normal" | "return" = "total",
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").InboundDashboard>> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/inbound/tables/meta?${kpiQuery(filters, { tab })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundSummary(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").OutboundDashboard>> {
  const res = await apiFetch(`${API_URL}/api/kpi/outbound/summary?${kpiQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundCharts(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").OutboundDashboard>> {
  const res = await apiFetch(`${API_URL}/api/kpi/outbound/charts?${kpiQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundTablesMeta(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  signal?: AbortSignal,
): Promise<Partial<import("@/types/kpi").OutboundDashboard>> {
  const res = await apiFetch(`${API_URL}/api/kpi/outbound/tables/meta?${kpiQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundTable(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  tab: "total" | "normal" | "return",
  table: "late_asns" | "top_products",
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiDetailPage & { table?: string; tabKey?: string }> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/inbound/tables?${kpiQuery(filters, {
      tab,
      table,
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundTable(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  table: "late_ontime" | "late_cutoff",
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiDetailPage & { table?: string }> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/outbound/tables?${kpiQuery(filters, {
      table,
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundDashboard(
  token: string,
  filters: {
    year: string;
    month: string;
    period: string;
    client: string;
  },
  tab: "total" | "normal" | "return" = "total",
  signal?: AbortSignal,
): Promise<import("@/types/kpi").InboundDashboard> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/inbound/dashboard?${kpiQuery(filters, { tab })}`,
    {
      headers: authHeaders(token),
      credentials: "include",
      signal,
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundDashboard(
  token: string,
  filters: {
    year: string;
    month: string;
    period: string;
    client: string;
  },
  signal?: AbortSignal,
): Promise<import("@/types/kpi").OutboundDashboard> {
  const res = await apiFetch(`${API_URL}/api/kpi/outbound/dashboard?${kpiQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundDetail(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiDetailPage> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/inbound/detail?${kpiQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundDetail(
  token: string,
  filters: { year: string; month: string; period: string; client: string },
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiDetailPage> {
  const res = await apiFetch(
    `${API_URL}/api/kpi/outbound/detail?${kpiQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}
