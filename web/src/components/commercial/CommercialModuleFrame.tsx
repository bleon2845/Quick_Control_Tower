"use client";

import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetCommercialMeta } from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

export default function CommercialModuleFrame({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { t, locale } = useTranslation();
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const metaQuery = useQuery({
    queryKey: ["commercial", "meta"],
    enabled: !authLoading && isAuthenticated,
    queryFn: () => apiGetCommercialMeta(),
    staleTime: 120_000,
  });
  const lastSyncLabel = formatLastSyncDateTime(metaQuery.data?.lastSync?.finishedAt, locale);
  if (pathname === "/platform/commercial/dashboard") return <>{children}</>;

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.commercial")}
        title={t("commercial.title")}
        subtitle={t("commercial.subtitle")}
        aside={
          lastSyncLabel ? (
            <p className="shrink-0 pt-1 text-xs text-ledger-ink-3 sm:text-sm">
              {t("commercial.lastSync")}: {lastSyncLabel}
            </p>
          ) : null
        }
      />
      {children}
    </div>
  );
}
