/** Resolve FastAPI base URL for browser vs server and dev proxy. */

const DIRECT_API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

/** Same-origin prefix proxied by Next.js rewrites in development. */
export const DEV_API_PROXY_PREFIX = "/qct-api";

export function getDirectApiBaseUrl(): string {
  return DIRECT_API_URL;
}

/**
 * Use Next.js `/qct-api` rewrite in the browser so the session cookie is same-origin.
 *
 * Required for local Docker (NODE_ENV=production on :3000 talking to API :8000):
 * cross-origin credentialed calls lose the HttpOnly cookie (localhost vs 127.0.0.1,
 * or Chrome third-party cookie rules). Opt out with NEXT_PUBLIC_API_DIRECT=true.
 */
export function prefersDevApiProxy(): boolean {
  if (process.env.NEXT_PUBLIC_API_DIRECT === "true") return false;
  if (typeof window === "undefined") return false;
  if (isLocalDevHost()) return true;
  if (process.env.NODE_ENV !== "development") return false;
  return true;
}

export function resolveApiBaseUrl(): string {
  if (prefersDevApiProxy()) return DEV_API_PROXY_PREFIX;
  return DIRECT_API_URL;
}

export function getApiBaseUrl(): string {
  return resolveApiBaseUrl();
}

/** FastAPI health path. Works when NEXT_PUBLIC_API_URL is origin or origin+/api. */
export function getApiHealthUrl(): string {
  return `${resolveApiBaseUrl().replace(/\/$/, "")}/health`;
}

/** True when the UI is opened from a local Next.js dev host (not a deployed domain). */
export function isLocalDevHost(): boolean {
  if (typeof window === "undefined") return process.env.NODE_ENV !== "production";
  const { hostname } = window.location;
  return hostname === "localhost" || hostname === "127.0.0.1";
}

/**
 * Long-running jobs (Finance Analysis, QB refresh). Prefer same-origin so the
 * httponly session cookie is sent (QCT-2026-02). Next.js proxyTimeout is raised
 * in next.config.js for these requests.
 */
export function resolveLongRunningApiBaseUrl(): string {
  return resolveApiBaseUrl();
}
