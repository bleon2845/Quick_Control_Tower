import { getDirectApiBaseUrl, getApiBaseUrl, resolveApiBaseUrl, resolveLongRunningApiBaseUrl } from "@/lib/apiBase";
import type {
  CommercialDashboard,
  CommercialFilterState,
  CommercialMeta,
  CommercialTableKey,
  CommercialTablePage,
} from "@/types/commercial";
import { commercialQuery } from "@/lib/commercialStream";
import type {
  FinanceAnalysisErrorDetail,
  FinanceAnalysisResult,
  FinanceDashboard,
  FinanceFilterState,
  FinanceMeta,
  FinanceTableKey,
  FinanceTablePage,
  FinanceUploadStatus,
} from "@/types/finance";
import { financeQuery } from "@/lib/financeStream";
import type {
  ActiveClientOption,
  AdminUser,
  AssignableProfile,
  CreateAdminUserPayload,
  CreateAdminUserResult,
  UpdateAdminUserPayload,
} from "@/types/admin-users";
import type {
  CarrierFilter,
  FedExValidationResult,
  RatesMeta,
  RatesPreviewResult,
} from "@/types/rates";
import type {
  OperationalOverviewDashboard,
  OperationalOverviewSummary,
} from "@/types/operational-overview";

export { getApiBaseUrl, getDirectApiBaseUrl, resolveApiBaseUrl, resolveLongRunningApiBaseUrl };

const API_UNREACHABLE =
  `Cannot reach API at ${getDirectApiBaseUrl()}. Ensure the backend is running (scripts/start-api.ps1 from repo root). ` +
  `In development, requests are proxied via /qct-api on the Next.js server. Restart npm run dev after changing env.`;

export async function apiCheckHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${resolveApiBaseUrl()}/health`, { method: "GET", cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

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
  firstName?: string | null;
  lastName?: string | null;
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

export class FinanceAnalysisRunError extends Error {
  detail: FinanceAnalysisErrorDetail;

  constructor(detail: FinanceAnalysisErrorDetail) {
    super(detail.message);
    this.name = "FinanceAnalysisRunError";
    this.detail = detail;
  }
}

async function parseFinanceAnalysisError(res: Response): Promise<FinanceAnalysisRunError> {
  try {
    const text = await res.text();
    if (!text) {
      return new FinanceAnalysisRunError({ message: `Request failed (${res.status})` });
    }
    try {
      const data = JSON.parse(text) as {
        detail?: string | FinanceAnalysisErrorDetail;
      };
      if (data.detail && typeof data.detail === "object" && "message" in data.detail) {
        return new FinanceAnalysisRunError(data.detail);
      }
      if (typeof data.detail === "string") {
        return new FinanceAnalysisRunError({ message: data.detail });
      }
    } catch {
      if (text.length <= 500) {
        return new FinanceAnalysisRunError({ message: text });
      }
    }
    return new FinanceAnalysisRunError({ message: `Request failed (${res.status})` });
  } catch {
    return new FinanceAnalysisRunError({ message: `Request failed (${res.status})` });
  }
}

async function parseError(res: Response): Promise<string> {
  try {
    const text = await res.text();
    if (!text) return `Request failed (${res.status})`;
    try {
      const data = JSON.parse(text) as {
        detail?: string | Array<{ msg?: string }>;
        message?: string;
      };
      if (typeof data.detail === "string") return data.detail;
      if (typeof data.message === "string") return data.message;
      if (Array.isArray(data.detail)) {
        return data.detail.map((d) => d.msg).filter(Boolean).join(", ") || `Request failed (${res.status})`;
      }
    } catch {
      if (text.length <= 300) {
        if (text.toLowerCase().includes("internal server error")) {
          return (
            "El servidor no respondió correctamente. Si estaba ejecutando Analysis, " +
            "puede tardar varios minutos: reinicie la API (uvicorn) y espere sin cerrar la página."
          );
        }
        return text;
      }
    }
    return `Request failed (${res.status})`;
  } catch {
    return `Request failed (${res.status})`;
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
    res = await apiFetch(`${resolveApiBaseUrl()}/api/auth/login`, {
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/auth/verify-2fa`, {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify({ sessionToken, code }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetMe(token?: string | null): Promise<{ user: AuthUser }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/auth/me`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error("Session invalid");
  return res.json();
}

export async function apiLogout(token?: string | null): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/auth/logout`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetDashboards(
  token: string,
): Promise<{ dashboards: Dashboard[]; userType: string; clientShortname: string | null }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/dashboards`, {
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
  await apiFetch(`${resolveApiBaseUrl()}/api/kpi/cache/invalidate${qs}`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetKpiMetrics(token: string): Promise<Record<string, unknown>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/metrics`, {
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/inbound/summary?${kpiQuery(filters)}`, {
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
    `${resolveApiBaseUrl()}/api/kpi/inbound/charts?${kpiQuery(filters, { tab })}`,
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
    `${resolveApiBaseUrl()}/api/kpi/inbound/tables/meta?${kpiQuery(filters, { tab })}`,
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/outbound/summary?${kpiQuery(filters)}`, {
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/outbound/charts?${kpiQuery(filters)}`, {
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/outbound/tables/meta?${kpiQuery(filters)}`, {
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
    `${resolveApiBaseUrl()}/api/kpi/inbound/tables?${kpiQuery(filters, {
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
    `${resolveApiBaseUrl()}/api/kpi/outbound/tables?${kpiQuery(filters, {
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
    `${resolveApiBaseUrl()}/api/kpi/inbound/dashboard?${kpiQuery(filters, { tab })}`,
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
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/outbound/dashboard?${kpiQuery(filters)}`, {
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
    `${resolveApiBaseUrl()}/api/kpi/inbound/detail?${kpiQuery(filters, {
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
    `${resolveApiBaseUrl()}/api/kpi/outbound/detail?${kpiQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiInvalidateFinanceCache(token: string): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/finance/cache/invalidate`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetFinanceMeta(token: string): Promise<FinanceMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceSummary(
  token: string,
  filters: FinanceFilterState,
  signal?: AbortSignal,
): Promise<Partial<FinanceDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/summary?${financeQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceCharts(
  token: string,
  filters: FinanceFilterState,
  signal?: AbortSignal,
): Promise<Partial<FinanceDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/charts?${financeQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceTablesMeta(
  token: string,
  filters: FinanceFilterState,
  signal?: AbortSignal,
): Promise<Partial<FinanceDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/tables/meta?${financeQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceTable(
  token: string,
  filters: FinanceFilterState,
  table: FinanceTableKey,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<FinanceTablePage> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/finance/tables?${financeQuery(filters, {
      table,
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceUploadStatus(token: string): Promise<FinanceUploadStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/status`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiUploadFinanceFile(
  token: string,
  kind: string,
  file: File,
): Promise<FinanceUploadStatus & { ok: boolean; rows?: number }> {
  const form = new FormData();
  form.append("file", file);
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/${kind}`, {
    method: "POST",
    headers,
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceBudget(token: string): Promise<FinanceUploadStatus & { ok: boolean; updated?: number }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/budget/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceCustomer(token: string): Promise<FinanceUploadStatus & { ok: boolean; updated?: number }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/customer/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceNewCustomer(token: string): Promise<FinanceUploadStatus & { ok: boolean; updated?: number }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/newcustomer/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiRefreshFinanceQbAnalytics(token: string): Promise<{ ok: boolean; counts: Record<string, number> }> {
  const res = await apiFetch(`${resolveLongRunningApiBaseUrl()}/api/finance/uploads/analytics/refresh`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadFinanceTemplate(token: string, kind: string): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/templates/${kind}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiRunFinanceAnalysis(
  token: string,
  body: { year: number; month: number; periodLabel: string; syncFullFile: boolean },
): Promise<FinanceAnalysisResult> {
  const res = await apiFetch(`${resolveLongRunningApiBaseUrl()}/api/finance/analysis/run`, {
    method: "POST",
    headers: { ...authHeaders(token), "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await parseFinanceAnalysisError(res);
  return res.json();
}

// --- Commercial KPIs ---

export async function apiInvalidateCommercialCache(token: string): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/commercial/cache/invalidate`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetCommercialMeta(token: string): Promise<CommercialMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/commercial/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetCommercialSummary(
  token: string,
  filters: CommercialFilterState,
  signal?: AbortSignal,
): Promise<Partial<CommercialDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/commercial/summary?${commercialQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetCommercialCharts(
  token: string,
  filters: CommercialFilterState,
  signal?: AbortSignal,
): Promise<Partial<CommercialDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/commercial/charts?${commercialQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetCommercialTablesMeta(
  token: string,
  filters: CommercialFilterState,
  signal?: AbortSignal,
): Promise<Partial<CommercialDashboard>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/commercial/tables/meta?${commercialQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetCommercialTable(
  token: string,
  filters: CommercialFilterState,
  table: CommercialTableKey,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<CommercialTablePage> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/commercial/tables?${commercialQuery(filters, {
      table,
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

// --- Operational Overview ---

export async function apiGetOperationalOverviewSummary(
  token: string,
  signal?: AbortSignal,
): Promise<OperationalOverviewSummary> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/operational-overview/summary`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOperationalOverviewDashboard(
  token: string,
  options?: { client?: string; signal?: AbortSignal },
): Promise<OperationalOverviewDashboard> {
  const params = new URLSearchParams();
  if (options?.client && options.client !== "All") {
    params.set("client", options.client);
  }
  const query = params.toString();
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/operational-overview/dashboard${query ? `?${query}` : ""}`,
    {
      headers: authHeaders(token),
      credentials: "include",
      signal: options?.signal,
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetRatesMeta(token: string): Promise<RatesMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadRatesTemplate(token: string): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/template`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiPreviewRatesFile(token: string, file: File): Promise<RatesPreviewResult> {
  const form = new FormData();
  form.append("file", file);
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/master/preview`, {
    method: "POST",
    headers,
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiValidateFedEx(token: string): Promise<FedExValidationResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/validate/fedex`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadRatesRunExport(token: string, runId: number): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/runs/${runId}/export`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiListAdminUsers(token: string): Promise<AdminUser[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListAdminProfiles(token: string): Promise<AssignableProfile[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/profiles`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListActiveClients(token: string): Promise<ActiveClientOption[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/clients/active`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCreateAdminUser(
  token: string,
  payload: CreateAdminUserPayload,
): Promise<CreateAdminUserResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiUpdateAdminUser(
  token: string,
  userId: number,
  payload: UpdateAdminUserPayload,
): Promise<AdminUser> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users/${userId}`, {
    method: "PATCH",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export type { CarrierFilter };
