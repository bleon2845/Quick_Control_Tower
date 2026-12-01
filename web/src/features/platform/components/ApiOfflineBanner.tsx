"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { apiCheckHealth, getApiHealthUrl, getDirectApiBaseUrl, isLocalDevHost } from "@/lib/api";
import { useTranslation } from "@/i18n/LanguageProvider";

/** A single timed-out /health during a long Finance SSE build is not an outage. */
const CONSECUTIVE_FAILURES_BEFORE_BANNER = 3;

export default function ApiOfflineBanner() {
  const { t } = useTranslation();
  const healthUrl = getApiHealthUrl();
  const backendUrl = getDirectApiBaseUrl();
  const localDev = isLocalDevHost();
  const lastCountedAt = useRef(0);
  const [failStreak, setFailStreak] = useState(0);

  const { data: online, isLoading, isFetching, dataUpdatedAt } = useQuery({
    queryKey: ["api", "health"],
    queryFn: apiCheckHealth,
    enabled: typeof window !== "undefined",
    refetchInterval: 15_000,
    staleTime: 10_000,
    retry: false,
  });

  useEffect(() => {
    if (isLoading || isFetching) return;
    if (online) {
      lastCountedAt.current = 0;
      setFailStreak(0);
      return;
    }
    if (!dataUpdatedAt || dataUpdatedAt === lastCountedAt.current) return;
    lastCountedAt.current = dataUpdatedAt;
    setFailStreak((count) => count + 1);
  }, [online, isLoading, isFetching, dataUpdatedAt]);

  if (isLoading || online || failStreak < CONSECUTIVE_FAILURES_BEFORE_BANNER) return null;

  return (
    <div
      role="alert"
      className="flex gap-3 rounded-xl border border-cabina-warn/40 bg-cabina-warn/10 p-4 text-sm text-cabina-t1"
    >
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-cabina-warn" />
      <div className="space-y-2">
        <p className="font-semibold text-cabina-t1">{t("apiOffline.title")}</p>
        <p className="text-cabina-t2">
          {t("apiOffline.cannotReach")}{" "}
          <span className="font-mono text-xs">{backendUrl}</span>
        </p>
        {localDev ? (
          <ol className="list-decimal space-y-1 pl-4 text-cabina-t2">
            <li>
              {t("apiOffline.devStep1Prefix")}{" "}
              <code className="rounded bg-cabina-s3 px-1.5 py-0.5 text-xs">.\scripts\start-api.ps1</code>{" "}
              {t("apiOffline.devStep1Or")}{" "}
              <code className="rounded bg-cabina-s3 px-1.5 py-0.5 text-xs">.\scripts\dev-enterprise.ps1</code>).
            </li>
            <li>
              {t("apiOffline.verifyHealth")}{" "}
              <a
                href={healthUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="underline hover:text-cabina-t1"
              >
                {healthUrl}
              </a>{" "}
              {t("apiOffline.returnsOk")}
            </li>
            <li>
              {t("apiOffline.devStep3Prefix")}{" "}
              <code className="rounded bg-cabina-s3 px-1.5 py-0.5 text-xs">http://localhost:3000</code>{" "}
              {t("apiOffline.devStep3Suffix")}
            </li>
          </ol>
        ) : (
          <ol className="list-decimal space-y-1 pl-4 text-cabina-t2">
            <li>{t("apiOffline.prodStep1")}</li>
            <li>
              {t("apiOffline.verifyHealth")}{" "}
              <a
                href={healthUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="underline hover:text-cabina-t1"
              >
                {healthUrl}
              </a>{" "}
              {t("apiOffline.returnsOk")}
            </li>
            <li>{t("apiOffline.prodStep3")}</li>
          </ol>
        )}
      </div>
    </div>
  );
}
