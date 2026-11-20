import {
  getDirectApiBaseUrl,
  getApiBaseUrl,
  getApiHealthUrl,
  isLocalDevHost,
  resolveApiBaseUrl,
  resolveLongRunningApiBaseUrl,
} from "@/lib/apiBase";
import type {
  CommercialDashboard,
  CommercialFilterState,
  CommercialMeta,
  CommercialTableKey,
  CommercialTablePage,
} from "@/types/commercial";
import { commercialQuery } from "@/lib/commercialStream";
import { brokerageQuery } from "@/lib/brokerageStream";
import type {
  BrokerageCharts,
  BrokerageFilterState,
  BrokerageMeta,
  BrokerageSummary,
  BrokerageTables,
  TransportSummaryPanel,
} from "@/types/brokerage";
import type {
  FinanceDashboard,
  FinanceFilterState,
  FinanceMeta,
  FinanceCustomerCatalogResponse,
  FinanceCustomerCatalogRow,
  FinanceCustomerCatalogWrite,
  FinanceTableKey,
  FinanceTablePage,
  FinanceUploadStatus,
} from "@/types/finance";
import type { EtlRunsResponse, EtlStatusResponse } from "@/types/etl-status";
import type {
  InboundAsnRow,
  OutboundOrderRow,
  ImportAsn,
  ImportAsnStatus,
  ImportDocumentsSummary,
  ImportMail,
  ImportMailStatus,
} from "@/types/import-documents";
import type { JobStatus } from "@/types/jobs";
import { jobErrorMessage } from "@/types/jobs";
import { financeQuery } from "@/lib/financeStream";
import type {
  ActiveClientOption,
  AdminUser,
  AssignableProfile,
  CreateAdminUserPayload,
  CreateAdminUserResult,
  FeatureCatalogItem,
  ResendInviteResult,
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
  OperationalHourlyView,
} from "@/types/operational-overview";
import type {
  FreightQuoteDetail,
  FreightQuoteList,
  FreightQuoteNotificationSetting,
  PublicQuoteCreated,
  PublicQuoteCityMatch,
  PublicQuoteCustomerOption,
  PublicQuoteLocationMatch,
  PublicQuotePayload,
  PublicQuotePlaceMatch,
  PublicQuotePort,
  PublicQuoteStateOption,
} from "@/types/public-quotes";

export {
  getApiBaseUrl,
  getApiHealthUrl,
  getDirectApiBaseUrl,
  isLocalDevHost,
  resolveApiBaseUrl,
  resolveLongRunningApiBaseUrl,
};

const HEALTH_TIMEOUT_MS = 8_000;

const API_UNREACHABLE =
  `Cannot reach API at ${getDirectApiBaseUrl()}. Ensure the backend is running (scripts/start-api.ps1 from repo root). ` +
  `In development, requests are proxied via /qct-api on the Next.js server. Restart npm run dev after changing env.`;

export async function apiCheckHealth(): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS);
  try {
    const res = await fetch(getApiHealthUrl(), {
      method: "GET",
      cache: "no-store",
      credentials: "include",
      signal: controller.signal,
    });
    if (!res.ok) return false;
    const data = (await res.json()) as { status?: string };
    return data.status === "ok";
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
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

export interface UserFeatureAccess {
  pageKey: string;
  featureKey: string;
  canRead: boolean;
  canWrite: boolean;
  href?: string | null;
}

export interface AuthUserFeatures {
  fullAccess: boolean;
  items: UserFeatureAccess[];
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
  features?: AuthUserFeatures;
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
          return "The server did not respond correctly. Check the API and finance worker logs.";
        }
        return text;
      }
    }
    return `Request failed (${res.status})`;
  } catch {
    return `Request failed (${res.status})`;
  }
}

/** Cookie session only (QCT-2026-02) — never put JWTs in Authorization / localStorage. */
function authHeaders(_token?: string | null, options?: { json?: boolean }): HeadersInit {
  if (options?.json === false) return {};
  return { "Content-Type": "application/json" };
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
    sessionToken: data.pending_token,
    message: data.message,
    dev_code: data.dev_code ?? null,
  };
}

export async function apiVerify2FA(
  sessionToken: string,
  code: string,
  _lang: string,
): Promise<{ user: AuthUser }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/auth/verify-2fa`, {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify({ pending_token: sessionToken, code }),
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

export async function apiSetupPassword(payload: {
  email: string;
  code: string;
  newPassword: string;
  confirmPassword: string;
}): Promise<{ message: string }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/auth/setup-password`, {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify({
      email: payload.email,
      code: payload.code,
      new_password: payload.newPassword,
      confirm_password: payload.confirmPassword,
    }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetDashboards(
  token: string | null,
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
    period: "All",
    client: filters.client,
    ...extra,
  });
  return params.toString();
}

export async function apiInvalidateKpiCache(
  token: string | null,
  dataset?: "inbound" | "outbound",
): Promise<void> {
  const qs = dataset ? `?dataset=${dataset}` : "";
  await apiFetch(`${resolveApiBaseUrl()}/api/kpi/cache/invalidate${qs}`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiListKpiInFull(
  token: string | null,
  params?: {
    limit?: number;
    offset?: number;
    q?: string;
    customer?: string;
    year?: string;
    month?: string;
  },
  signal?: AbortSignal,
): Promise<import("@/types/kpi-in-full").InFullListResponse> {
  const search = new URLSearchParams();
  search.set("limit", String(params?.limit ?? 200));
  search.set("offset", String(params?.offset ?? 0));
  if (params?.q) search.set("q", params.q);
  if (params?.customer && params.customer !== "All") search.set("customer", params.customer);
  if (params?.year && params.year !== "All") search.set("year", params.year);
  if (params?.month && params.month !== "All") search.set("month", params.month);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full?${search.toString()}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCreateKpiInFull(
  token: string | null,
  payload: import("@/types/kpi-in-full").InFullNovedadPayload,
): Promise<import("@/types/kpi-in-full").InFullWriteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiPatchKpiInFullBulk(
  token: string | null,
  payload: import("@/types/kpi-in-full").InFullBulkPatch,
): Promise<import("@/types/kpi-in-full").InFullWriteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full/bulk`, {
    method: "PATCH",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDeleteKpiInFull(
  token: string | null,
  keys: import("@/types/kpi-in-full").InFullRowKey[],
): Promise<import("@/types/kpi-in-full").InFullDeleteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full/delete`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify({ keys }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiUploadKpiInFullExcel(
  token: string | null,
  file: File,
): Promise<import("@/types/kpi-in-full").InFullWriteResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full/upload`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadKpiInFullTemplate(token: string | null): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/in-full/template`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

function onTimeQuery(stream: import("@/types/kpi-on-time").OnTimeStream, extra?: Record<string, string>) {
  const search = new URLSearchParams({ stream });
  if (extra) {
    Object.entries(extra).forEach(([key, value]) => {
      if (value) search.set(key, value);
    });
  }
  return search.toString();
}

export async function apiListKpiOnTimeLate(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  filters: { year: string; month: string; period: string; client: string },
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi-on-time").OnTimeLateListResponse> {
  const extra: Record<string, string> = {
    year: filters.year,
    month: filters.month,
    client: filters.client,
    page: String(page),
    pageSize: String(pageSize),
  };
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time?${onTimeQuery(stream, extra)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiSaveKpiOnTimeJustification(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  payload: import("@/types/kpi-on-time").OnTimeJustificationPayload,
): Promise<import("@/types/kpi-on-time").OnTimeWriteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time/justification?${onTimeQuery(stream)}`, {
    method: "PUT",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCreateKpiOnTime(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  payload: import("@/types/kpi-on-time").OnTimeNovedadPayload,
): Promise<import("@/types/kpi-on-time").OnTimeWriteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time?${onTimeQuery(stream)}`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiPatchKpiOnTimeBulk(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  payload: import("@/types/kpi-on-time").OnTimeBulkPatch,
): Promise<import("@/types/kpi-on-time").OnTimeWriteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time/bulk?${onTimeQuery(stream)}`, {
    method: "PATCH",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDeleteKpiOnTime(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  keys: string[],
): Promise<import("@/types/kpi-on-time").OnTimeDeleteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time/delete?${onTimeQuery(stream)}`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify({ keys }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiUploadKpiOnTimeExcel(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
  file: File,
): Promise<import("@/types/kpi-on-time").OnTimeWriteResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time/upload?${onTimeQuery(stream)}`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadKpiOnTimeTemplate(
  token: string | null,
  stream: import("@/types/kpi-on-time").OnTimeStream,
): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/on-time/template?${onTimeQuery(stream)}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiGetKpiMetrics(token?: string | null): Promise<Record<string, unknown>> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/metrics`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundMeta(
  token?: string | null,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/inbound/meta`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetInboundSummary(
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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

export async function apiGetOutboundMeta(
  token?: string | null,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/kpi/outbound/meta`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundSummary(
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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

export async function apiGetOutboundInFullAnalysis(
  token: string | null,
  filters: { year: string; month: string; period: string; client: string },
  section: { type?: string; responsible?: string; status?: string },
  signal?: AbortSignal,
): Promise<import("@/types/kpi").OutboundInFullAnalysis> {
  const extra: Record<string, string> = {};
  if (section.type && section.type !== "All") extra.type = section.type;
  if (section.responsible && section.responsible !== "All") extra.responsible = section.responsible;
  if (section.status && section.status !== "All") extra.status = section.status;
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/kpi/outbound/in-full/analysis?${kpiQuery(filters, extra)}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetOutboundInFullDetail(
  token: string | null,
  filters: { year: string; month: string; period: string; client: string },
  section: { type?: string; responsible?: string; status?: string },
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<import("@/types/kpi").KpiDetailPage> {
  const extra: Record<string, string> = {
    page: String(page),
    pageSize: String(pageSize),
  };
  if (section.type && section.type !== "All") extra.type = section.type;
  if (section.responsible && section.responsible !== "All") extra.responsible = section.responsible;
  if (section.status && section.status !== "All") extra.status = section.status;
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/kpi/outbound/in-full/detail?${kpiQuery(filters, extra)}`,
    { headers: authHeaders(token), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiInvalidateFinanceCache(token?: string | null): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/finance/cache/invalidate`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetFinanceMeta(token?: string | null): Promise<FinanceMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceSummary(
  token: string | null,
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

export async function apiGetFinanceWarehouseBilling(
  token: string | null,
  filters: FinanceFilterState,
  signal?: AbortSignal,
): Promise<NonNullable<FinanceDashboard["warehouseBilling"]>> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/finance/warehouse-billing?${financeQuery(filters)}`,
    {
      headers: authHeaders(token),
      credentials: "include",
      signal,
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceCharts(
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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

export async function apiGetFinanceUploadStatus(token?: string | null): Promise<FinanceUploadStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/status`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiClearFinanceSystemFiles(token?: string | null): Promise<void> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/clear-system-files`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
    keepalive: true,
  });
  if (!res.ok) throw new Error(await parseError(res));
}

export async function apiGetJob(jobId: string, token?: string | null): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/jobs/${jobId}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetActiveJobs(token?: string | null): Promise<JobStatus[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/jobs?active=true`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { jobs?: JobStatus[] };
  return data.jobs ?? [];
}

export async function apiGetEtlStatus(token?: string | null): Promise<EtlStatusResponse> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/etl/status`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<EtlStatusResponse>;
}

export type GeneralTariffWeekCell = {
  quantity: number | null;
  orders: number | null;
  monthly: number | null;
};

export type GeneralTariffSummary = {
  year: number;
  month: number;
  client: string | null;
  weeks: { start: string; end: string; label: string }[];
  items: { service: string; item: string; fee: number | null; weeks: GeneralTariffWeekCell[] }[];
  cards: { label: string; lines: { item: string; cost: number | null }[] }[];
};

export async function apiGetGeneralTariff(
  year: number,
  month: number,
  client?: string | null,
  token?: string | null,
): Promise<GeneralTariffSummary> {
  const params = new URLSearchParams({ year: String(year), month: String(month) });
  if (client) params.set("client", client);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/general-tariff?${params.toString()}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<GeneralTariffSummary>;
}

export async function apiUploadGeneralTariff(file: File, client: string): Promise<{ rows: number; client: string }> {
  const form = new FormData();
  form.append("file", file);
  form.append("client", client);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/general-tariff`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<{ rows: number; client: string }>;
}

export async function apiDownloadGeneralTariffTemplate(client: string): Promise<Blob> {
  const params = new URLSearchParams({ client });
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/general-tariff/template?${params.toString()}`, {
    headers: authHeaders(null),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiGetInboundAsns(
  year: number,
  month: number,
  client?: string | null,
  token?: string | null,
): Promise<{ asns: InboundAsnRow[] }> {
  const params = new URLSearchParams({ year: String(year), month: String(month) });
  if (client && client !== "All") params.set("client", client);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/inbound-asns?${params.toString()}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<{ asns: InboundAsnRow[] }>;
}

export async function apiGetOutboundOrders(
  year: number,
  month: number,
  client?: string | null,
  token?: string | null,
): Promise<{ orders: OutboundOrderRow[] }> {
  const params = new URLSearchParams({ year: String(year), month: String(month) });
  if (client && client !== "All") params.set("client", client);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/outbound-orders?${params.toString()}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<{ orders: OutboundOrderRow[] }>;
}

export async function apiGetImportDocumentsSummary(
  days = 30,
  token?: string | null,
): Promise<ImportDocumentsSummary> {
  const params = new URLSearchParams({ days: String(days) });
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/automations/import-documents/summary?${params.toString()}`,
    { headers: authHeaders(token), credentials: "include" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<ImportDocumentsSummary>;
}

export async function apiGetImportDocumentsMails(
  days = 30,
  status?: ImportMailStatus | null,
  token?: string | null,
): Promise<{ mails: ImportMail[] }> {
  const params = new URLSearchParams({ days: String(days) });
  if (status) params.set("status", status);
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/automations/import-documents/mails?${params.toString()}`,
    { headers: authHeaders(token), credentials: "include" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<{ mails: ImportMail[] }>;
}

export async function apiGetImportDocumentsAsns(
  days = 30,
  status?: ImportAsnStatus | null,
  search?: string | null,
  token?: string | null,
): Promise<{ asns: ImportAsn[] }> {
  const params = new URLSearchParams({ days: String(days) });
  if (status) params.set("status", status);
  if (search?.trim()) params.set("q", search.trim());
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/automations/import-documents/asns?${params.toString()}`,
    { headers: authHeaders(token), credentials: "include" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<{ asns: ImportAsn[] }>;
}

export async function apiGetEtlRuns(days = 3, token?: string | null): Promise<EtlRunsResponse> {
  const params = new URLSearchParams({ days: String(days) });
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/etl/runs?${params.toString()}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<EtlRunsResponse>;
}

export async function waitForJob(
  jobId: string,
  onUpdate?: (job: JobStatus) => void,
  token?: string | null,
): Promise<JobStatus> {
  for (;;) {
    const job = await apiGetJob(jobId, token);
    onUpdate?.(job);
    if (job.status === "succeeded" || job.status === "failed") return job;
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
}

export async function apiUploadFinanceFile(
  token: string | null,
  kind: string,
  file: File,
): Promise<JobStatus> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/${kind}`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceBudget(token?: string | null): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/budget/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceCustomer(token?: string | null): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/customer/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCommitFinanceNewCustomer(token?: string | null): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/newcustomer/commit`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiRefreshFinanceQbAnalytics(token?: string | null): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/analytics/refresh`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiRefreshWarehousePallets(
  token: string | null,
  body: { year: number; month: number },
): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/uploads/warehouse-pallets/refresh`, {
    method: "POST",
    headers: { ...authHeaders(token), "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadFinanceTemplate(token: string | null, kind: string): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/templates/${kind}`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiRunFinanceAnalysis(
  token: string | null,
  body: { year: number; month: number; periodLabel: string; syncFullFile: boolean },
): Promise<JobStatus> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/analysis/run`, {
    method: "POST",
    headers: { ...authHeaders(token), "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCloseFinanceMonth(
  token: string | null,
  body: { year: number; month: number },
): Promise<{ ok: boolean; year: number; month: number }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/close-month`, {
    method: "POST",
    headers: { ...authHeaders(token), "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListFinanceCustomers(filters?: {
  customer?: string;
  bdm?: string;
  assignedBdm?: string;
}): Promise<FinanceCustomerCatalogResponse> {
  const params = new URLSearchParams();
  if (filters?.customer) params.set("customer", filters.customer);
  if (filters?.bdm) params.set("bdm", filters.bdm);
  if (filters?.assignedBdm) params.set("assignedBdm", filters.assignedBdm);
  const query = params.toString();
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/finance/catalog/customers${query ? `?${query}` : ""}`,
    { credentials: "include" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCreateFinanceCustomer(
  body: FinanceCustomerCatalogWrite,
): Promise<{ ok: boolean; row: FinanceCustomerCatalogRow }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/catalog/customers`, {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiUpdateFinanceCustomer(
  body: FinanceCustomerCatalogWrite,
): Promise<{ ok: boolean; row: FinanceCustomerCatalogRow }> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/catalog/customers`, {
    method: "PUT",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export { jobErrorMessage };

// --- Commercial KPIs ---

export async function apiInvalidateCommercialCache(token?: string | null): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/commercial/cache/invalidate`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetCommercialMeta(token?: string | null): Promise<CommercialMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/commercial/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetCommercialSummary(
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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
  token: string | null,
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

// --- Brokerage (Primus shipments) ---

export async function apiInvalidateBrokerageCache(token?: string | null): Promise<void> {
  await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/cache/invalidate`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
}

export async function apiGetBrokerageMeta(token?: string | null): Promise<BrokerageMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetBrokerageSummary(
  token: string | null,
  filters: BrokerageFilterState,
  signal?: AbortSignal,
): Promise<BrokerageSummary> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/summary?${brokerageQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetBrokerageCharts(
  token: string | null,
  filters: BrokerageFilterState,
  signal?: AbortSignal,
): Promise<BrokerageCharts> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/charts?${brokerageQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export type QuotesVsBookedPage = {
  rows: Array<{
    quoteDate: string | null;
    quoteNumber: string | null;
    costQuoteId: number | null;
    originZip: string | null;
    destinationZip: string | null;
    pieces: string | null;
    weight: number | null;
    uom: string | null;
    vendor: string | null;
    scac: string | null;
    quoteTotal: number | null;
    line: string | null;
    salesRep: string | null;
    booked: boolean;
    bolNumbers: string | null;
  }>;
  quoted: number;
  booked: number;
  page: number;
  pageSize: number;
  totalRows: number;
  totalPages: number;
};

export async function apiGetBrokerageQuotes(
  filters: BrokerageFilterState,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<QuotesVsBookedPage> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/quotes?${brokerageQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(null), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export type TransportQuotesCard = {
  line: string;
  source: string;
  label: string;
  value: number;
  quoteCount: number;
  trend: number[];
  avgPriorMonthPct: number | null;
  sharePct: number;
  accentColor: string;
};

export type TransportQuotesTableRow = {
  dataOrigin: string;
  line: string;
  quoteId: string | null;
  quoteValue: number | null;
  quoteDate: string | null;
  status: string | null;
  serviceNumber: string | null;
  origin: string | null;
  destination: string | null;
  originCity: string | null;
  originState: string | null;
  originZip: string | null;
  destinationCity: string | null;
  destinationState: string | null;
  destinationZip: string | null;
  pieces: string | null;
  weight: number | null;
  responsible: string | null;
  client: string | null;
};

export type TransportQuotesPanel = {
  cards: TransportQuotesCard[];
  table: {
    rows: TransportQuotesTableRow[];
    year: number;
    month: number;
    page: number;
    pageSize: number;
    totalRows: number;
    totalPages: number;
  };
  lastSync: {
    primus: string | null;
    quickApp: string | null;
  };
  year: number;
  month: number;
};

export async function apiGetBrokerageQuotesPanel(
  filters: BrokerageFilterState,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<TransportQuotesPanel> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/quotes-panel?${brokerageQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(null), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export type TransportServicesReviewBucket = "currentMonth" | "priorMonth" | "older";

export type TransportServicesTableRow = {
  dataOrigin: string;
  line: string | null;
  serviceNumber: string | null;
  serviceDate: string | null;
  status: string | null;
  stage?: string | null;
  amount: number | null;
  salesRep: string | null;
  client: string | null;
  catalogMatched: boolean;
  bdm: string | null;
  assignedBdm: string | null;
  missingBdm: boolean;
  missingAssignedBdm: boolean;
  daysOpen?: number | null;
  reviewBucket?: TransportServicesReviewBucket;
  isOpen?: boolean;
};

export type TransportServicesUnmatchedClient = {
  client: string;
  serviceCount: number;
  origins: string[];
};

export type TransportServicesPanel = {
  year: number;
  month: number;
  table: {
    rows: TransportServicesTableRow[];
    page: number;
    pageSize: number;
    totalRows: number;
    totalPages: number;
  };
  alert: {
    unmatchedClientCount: number;
    unmatchedClients: TransportServicesUnmatchedClient[];
    missingBdmServiceCount: number;
    missingAssignedBdmServiceCount: number;
    openCurrentMonthCount?: number;
    openPriorMonthCount?: number;
    openOlderCount?: number;
  };
  lastSync: {
    primus: string | null;
    quickApp: string | null;
  };
  generatedAt: string;
};

export async function apiGetBrokerageServicesPanel(
  filters: BrokerageFilterState,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<TransportServicesPanel> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/services-panel?${brokerageQuery(filters, {
      page: String(page),
      pageSize: String(pageSize),
    })}`,
    { headers: authHeaders(null), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetBrokerageSummaryPanel(
  filters: BrokerageFilterState,
  signal?: AbortSignal,
): Promise<TransportSummaryPanel> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/summary-panel?${brokerageQuery(filters)}`,
    { headers: authHeaders(null), credentials: "include", signal },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetFinanceQuotesPanel(
  year: number,
  month: number,
  signal?: AbortSignal,
): Promise<Pick<FinanceDashboard, "quotesCards" | "quotesWonHistory" | "quotesMeta">> {
  const params = new URLSearchParams({
    year: String(year),
    month: String(month),
    businessLine: "All",
    bdm: "All",
    customer: "All",
  });
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/finance/quotes-panel?${params}`, {
    headers: authHeaders(null),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetBrokerageTables(
  token: string | null,
  filters: BrokerageFilterState,
  signal?: AbortSignal,
): Promise<BrokerageTables> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/tables?${brokerageQuery(filters)}`, {
    headers: authHeaders(token),
    credentials: "include",
    signal,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

// --- Operational Overview ---

export async function apiGetOperationalOverviewSummary(
  token: string | null,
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
  token: string | null,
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

export async function apiGetOperationalOverviewHourly(options?: {
  client?: string;
  signal?: AbortSignal;
}): Promise<OperationalHourlyView> {
  const params = new URLSearchParams();
  if (options?.client && options.client !== "All") {
    params.set("client", options.client);
  }
  const query = params.toString();
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/operational-overview/hourly${query ? `?${query}` : ""}`,
    {
      headers: authHeaders(null),
      credentials: "include",
      signal: options?.signal,
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiGetRatesMeta(token?: string | null): Promise<RatesMeta> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/meta`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadRatesTemplate(token?: string | null): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/template`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiPreviewRatesFile(token: string | null, file: File): Promise<RatesPreviewResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/master/preview`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiValidateFedEx(token?: string | null): Promise<FedExValidationResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/validate/fedex`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDownloadRatesRunExport(token: string | null, runId: number): Promise<Blob> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/rates/runs/${runId}/export`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.blob();
}

export async function apiListAdminUsers(token?: string | null): Promise<AdminUser[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListAdminProfiles(token?: string | null): Promise<AssignableProfile[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/profiles`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListActiveClients(token?: string | null): Promise<ActiveClientOption[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/clients/active`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiCreateAdminUser(
  token: string | null,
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
  token: string | null,
  userId: number,
  payload: UpdateAdminUserPayload,
): Promise<AdminUser> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users/${userId}`, {
    method: "PATCH",
    headers: authHeaders(token),
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    if (res.status === 401) {
      throw new Error("Session expired. Sign in again and retry.");
    }
    throw new Error(await parseError(res));
  }
  return res.json();
}

export async function apiResendAdminInvite(
  token: string | null,
  userId: number,
): Promise<ResendInviteResult> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users/${userId}/resend-invite`, {
    method: "POST",
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiDeleteAdminUser(token: string | null, userId: number): Promise<void> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/users/${userId}`, {
    method: "DELETE",
    headers: authHeaders(token, { json: false }),
    credentials: "include",
  });
  if (!res.ok) {
    if (res.status === 401) {
      throw new Error("Session expired. Sign in again and retry.");
    }
    throw new Error(await parseError(res));
  }
}

export async function apiListAdminFeatures(
  token?: string | null,
): Promise<FeatureCatalogItem[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/admin/features`, {
    headers: authHeaders(token),
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function apiListPublicQuoteStates(): Promise<PublicQuoteStateOption[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/public-quotes/locations/states`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { states: PublicQuoteStateOption[] };
  return data.states;
}

export async function apiListPublicQuoteCities(state: string): Promise<string[]> {
  const params = new URLSearchParams({ state });
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/locations/cities?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { cities: string[] };
  return data.cities;
}

export async function apiSearchPublicQuoteCities(
  query: string,
  stateCode?: string,
): Promise<PublicQuoteCityMatch[]> {
  const params = new URLSearchParams({ q: query });
  if (stateCode) params.set("state", stateCode);
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/locations/cities/search?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { cities: PublicQuoteCityMatch[] };
  return data.cities;
}

export async function apiSearchPublicQuotePlaces(filters: {
  country?: string;
  stateCode?: string;
  city?: string;
  zipCode?: string;
}): Promise<PublicQuotePlaceMatch[]> {
  const params = new URLSearchParams();
  if (filters.country) params.set("country", filters.country);
  if (filters.stateCode) params.set("state", filters.stateCode);
  if (filters.city) params.set("city", filters.city);
  if (filters.zipCode) params.set("zip", filters.zipCode);
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/locations/places?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { places: PublicQuotePlaceMatch[] };
  return data.places;
}

export async function apiListPublicQuoteZips(state: string, city: string): Promise<string[]> {
  const params = new URLSearchParams({ state, city });
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/locations/zips?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { zips: string[] };
  return data.zips;
}

export async function apiLookupPublicQuoteZip(
  zipCode: string,
  stateCode?: string,
): Promise<PublicQuoteLocationMatch[]> {
  const params = new URLSearchParams({ zip: zipCode });
  if (stateCode) params.set("state", stateCode);
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/locations/lookup?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { locations: PublicQuoteLocationMatch[] };
  return data.locations;
}

export async function apiListPublicQuotePorts(): Promise<PublicQuotePort[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/public-quotes/ports`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { ports: PublicQuotePort[] };
  return data.ports;
}

export async function apiLookupPublicQuotePort(zipCode: string): Promise<PublicQuotePort[]> {
  const params = new URLSearchParams({ zip: zipCode });
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/ports/lookup?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { ports: PublicQuotePort[] };
  return data.ports;
}

export async function apiSearchPublicQuoteCustomers(query: string): Promise<PublicQuoteCustomerOption[]> {
  const params = new URLSearchParams({ q: query });
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/public-quotes/customers?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { customers: PublicQuoteCustomerOption[] };
  return data.customers;
}

export async function apiListPublicQuoteBdms(): Promise<string[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/public-quotes/bdms`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { bdms: string[] };
  return data.bdms;
}

export async function apiListFreightQuoteNotifications(): Promise<FreightQuoteNotificationSetting[]> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/freight-quote-notifications`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { settings: FreightQuoteNotificationSetting[] };
  return data.settings;
}

export async function apiSaveFreightQuoteNotification(
  serviceType: string,
  payload: { recipients: string[] },
): Promise<FreightQuoteNotificationSetting[]> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/freight-quote-notifications/${encodeURIComponent(serviceType)}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      body: JSON.stringify(payload),
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  const data = (await res.json()) as { settings: FreightQuoteNotificationSetting[] };
  return data.settings;
}

export async function apiListFreightQuotes(filters: {
  year: number;
  month: number;
  preparerEmail?: string;
  serviceType?: string;
}): Promise<FreightQuoteList> {
  const params = new URLSearchParams({
    year: String(filters.year),
    month: String(filters.month),
  });
  if (filters.preparerEmail) params.set("preparer_email", filters.preparerEmail);
  if (filters.serviceType) params.set("service_type", filters.serviceType);
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/brokerage/freight-quotes?${params.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<FreightQuoteList>;
}

export async function apiGetFreightQuote(quoteNumber: string): Promise<FreightQuoteDetail> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/freight-quotes/${encodeURIComponent(quoteNumber)}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<FreightQuoteDetail>;
}

export async function apiUpdateFreightQuote(
  quoteNumber: string,
  payload: PublicQuotePayload,
): Promise<PublicQuoteCreated> {
  const res = await apiFetch(
    `${resolveApiBaseUrl()}/api/brokerage/freight-quotes/${encodeURIComponent(quoteNumber)}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      body: JSON.stringify(payload),
    },
  );
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<PublicQuoteCreated>;
}

export async function apiSubmitPublicQuote(payload: PublicQuotePayload): Promise<PublicQuoteCreated> {
  const res = await apiFetch(`${resolveApiBaseUrl()}/api/public-quotes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<PublicQuoteCreated>;
}

export type { CarrierFilter };
