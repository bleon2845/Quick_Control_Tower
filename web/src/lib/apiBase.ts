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
 * Finance Analysis can run several minutes against RDS. Next.js dev rewrites proxy
 * defaults to 30s — bypass proxy for long POST jobs (direct API + CORS).
 */
export function resolveLongRunningApiBaseUrl(): string {
  if (typeof window !== "undefined" && useDevApiProxy()) {
    return getDirectApiBaseUrl();
  }
  return resolveApiBaseUrl();
}
