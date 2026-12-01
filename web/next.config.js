/** @type {import('next').NextConfig} */
const { readMeasurement } = require("./src/shared/config/measurement");
const measurement = readMeasurement(
  process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID,
  process.env.NEXT_PUBLIC_PRIVACY_URL,
);

const apiBackend = (
  process.env.API_BACKEND_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

const isProd = process.env.NODE_ENV === "production";

function buildContentSecurityPolicy(allowGoogle) {
  const connect = new Set(["'self'", apiBackend]);
  const publicApi = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
  if (publicApi) connect.add(publicApi);

  // Dev: HMR websockets + direct API (long-running / fallback).
  if (!isProd) {
    connect.add("ws:");
    connect.add("wss:");
    connect.add("http://127.0.0.1:8000");
    connect.add("http://localhost:8000");
  }

  // Next.js hydration needs 'unsafe-inline' for scripts; 'unsafe-eval' only in dev (HMR).
  const scriptSrc = [isProd ? "'self' 'unsafe-inline'" : "'self' 'unsafe-inline' 'unsafe-eval'"];
  const imgSrc = ["'self'", "data:", "blob:"];
  if (allowGoogle) {
    scriptSrc.push("https://www.googletagmanager.com");
    connect.add("https://*.google-analytics.com");
    connect.add("https://*.analytics.google.com");
    connect.add("https://www.googletagmanager.com");
    imgSrc.push("https://*.google-analytics.com", "https://www.googletagmanager.com");
  }

  return [
    "default-src 'self'",
    `script-src ${scriptSrc.join(" ")}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src ${imgSrc.join(" ")}`,
    "font-src 'self' data:",
    `connect-src ${[...connect].join(" ")}`,
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
}

/** Security headers (QCT-2026-10). Prefer also setting these on the reverse proxy. */
const securityHeaders = [
  {
    key: "Strict-Transport-Security",
    value: "max-age=31536000; includeSubDomains",
  },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "geolocation=(), camera=(), microphone=()",
  },
];

const strictCsp = { key: "Content-Security-Policy", value: buildContentSecurityPolicy(false) };
const publicCsp = {
  key: "Content-Security-Policy",
  value: buildContentSecurityPolicy(measurement !== null),
};
const robotsTag = { key: "X-Robots-Tag", value: "noindex, nofollow" };

function privateHeaders(source) {
  return { source, headers: [robotsTag, strictCsp] };
}

const nextConfig = {
  reactStrictMode: true,
  devIndicators: {
    appIsrStatus: false,
  },
  // Finance Analysis and QB refresh can exceed the default 30s dev-proxy limit.
  experimental: {
    proxyTimeout: 600_000,
  },
  // Dev proxy: browser calls /qct-api/* on the Next origin; Next forwards to FastAPI.
  // Avoids CORS and Chrome "Private Network Access" when opening via LAN IP (192.168.x.x).
  async rewrites() {
    return [
      {
        source: "/qct-api/:path*",
        destination: `${apiBackend}/:path*`,
      },
    ];
  },
  async headers() {
    return [
      { source: "/:path*", headers: [...securityHeaders, strictCsp] },
      { source: "/", headers: [publicCsp] },
      { source: "/es", headers: [publicCsp] },
      privateHeaders("/platform"),
      privateHeaders("/platform/:path*"),
      privateHeaders("/auth"),
      privateHeaders("/auth/:path*"),
      privateHeaders("/dashboard"),
      privateHeaders("/dashboard/:path*"),
      privateHeaders("/quotes"),
      privateHeaders("/quotes/:path*"),
      privateHeaders("/qct-api"),
      privateHeaders("/qct-api/:path*"),
    ];
  },
  // Solo para build Docker (DOCKER_BUILD=1); en local evita conflictos con .next/OneDrive
  ...(process.env.DOCKER_BUILD === "1" ? { output: "standalone" } : {}),
};

module.exports = nextConfig;
