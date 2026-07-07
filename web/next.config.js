/** @type {import('next').NextConfig} */
const apiBackend = (
  process.env.API_BACKEND_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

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
  // Solo para build Docker (DOCKER_BUILD=1); en local evita conflictos con .next/OneDrive
  ...(process.env.DOCKER_BUILD === "1" ? { output: "standalone" } : {}),
};

module.exports = nextConfig;
