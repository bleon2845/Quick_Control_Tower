"use client";

import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { apiCheckHealth, getApiBaseUrl, getDirectApiBaseUrl } from "@/lib/api";

export default function ApiOfflineBanner() {
  const apiUrl = getApiBaseUrl();

  const { data: online, isLoading } = useQuery({
    queryKey: ["api", "health"],
    queryFn: apiCheckHealth,
    refetchInterval: 15_000,
    staleTime: 10_000,
    retry: false,
  });

  if (isLoading || online) return null;

  return (
    <div
      role="alert"
      className="glass-card flex gap-3 border-amber-400/40 bg-amber-400/10 p-4 text-sm text-amber-100"
    >
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
      <div className="space-y-2">
        <p className="font-semibold text-amber-200">Backend API unavailable</p>
        <p className="text-amber-100/90">
          Cannot reach API (backend:{" "}
          <span className="font-mono text-xs">{getDirectApiBaseUrl()}</span>
          {apiUrl.startsWith("/") ? (
            <>
              ; dev proxy: <span className="font-mono text-xs">{apiUrl}</span>
            </>
          ) : null}
          ).
        </p>
        <ol className="list-decimal space-y-1 pl-4 text-amber-100/90">
          <li>
            From repo root run{" "}
            <code className="rounded bg-black/30 px-1.5 py-0.5 text-xs">.\scripts\start-api.ps1</code>{" "}
            (or <code className="rounded bg-black/30 px-1.5 py-0.5 text-xs">.\scripts\dev-enterprise.ps1</code>).
          </li>
          <li>
            Verify{" "}
            <a
              href={`${apiUrl}/health`}
              target="_blank"
              rel="noopener noreferrer"
              className="underline hover:text-white"
            >
              {apiUrl}/health
            </a>{" "}
            returns <code className="text-xs">{`{"status":"ok"}`}</code>.
          </li>
          <li>
            Open the web app at{" "}
            <code className="rounded bg-black/30 px-1.5 py-0.5 text-xs">http://localhost:3000</code>{" "}
            (not the Network IP from Next.js unless you configure LAN access).
          </li>
        </ol>
      </div>
    </div>
  );
}
