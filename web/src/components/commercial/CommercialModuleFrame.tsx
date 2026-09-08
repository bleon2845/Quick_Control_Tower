"use client";

import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetCommercialMeta } from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

export default function CommercialModuleFrame({ children }: { children: React.ReactNode }) {
  const { t, locale } = useTranslation();
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const metaQuery = useQuery({
    queryKey: ["commercial", "meta"],
    enabled: !authLoading && isAuthenticated,
    queryFn: () => apiGetCommercialMeta(),
    staleTime: 120_000,
  });
  const lastSyncLabel = formatLastSyncDateTime(metaQuery.data?.lastSync?.finishedAt, locale);

  return (
    <div className="w-full">
      <div className="mb-8 border-b border-quick-yellow/20 pb-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
              {t("sidebar.commercial")}
            </div>
            <h1 className="font-display text-3xl font-bold text-white">{t("commercial.title")}</h1>
            <p className="mt-2 max-w-3xl text-quick-gray-light">{t("commercial.subtitle")}</p>
          </div>
          {lastSyncLabel ? (
            <p className="shrink-0 pt-1 text-xs text-quick-gray-light sm:text-sm">
              {t("commercial.lastSync")}: {lastSyncLabel}
            </p>
          ) : null}
        </div>
      </div>
      {children}
    </div>
  );
}
