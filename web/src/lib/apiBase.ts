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

/** Use Next.js dev proxy in the browser to avoid CORS / Private Network Access blocks. */
export function useDevApiProxy(): boolean {
  if (process.env.NEXT_PUBLIC_API_DIRECT === "true") return false;
  if (process.env.NODE_ENV !== "development") return false;
  if (typeof window === "undefined") return false;
  return true;
}

export function resolveApiBaseUrl(): string {
  if (useDevApiProxy()) return DEV_API_PROXY_PREFIX;
  return DIRECT_API_URL;
}

export function getApiBaseUrl(): string {
  return resolveApiBaseUrl();
}

/**
 * Long-running jobs (Finance Analysis, QB refresh). Prefer same-origin so the
 * httponly session cookie is sent (QCT-2026-02). Next.js proxyTimeout is raised
 * in next.config.js for these requests.
 */
export function resolveLongRunningApiBaseUrl(): string {
  return resolveApiBaseUrl();
}
