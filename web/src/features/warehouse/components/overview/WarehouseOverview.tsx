"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Filter } from "lucide-react";
import { getOperationalOverviewDashboard } from "@/features/warehouse/api/overview";
import OperationalHourlyViewPanel from "@/features/warehouse/components/overview/hourly/OperationalHourlyView";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";

export function WarehouseOverview() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t, locale } = useTranslation();
  const [client, setClient] = useState("All");

  const dashboardQuery = useQuery({
    queryKey: ["operational-overview", "dashboard", client],
    queryFn: ({ signal }) => {
      if (!isAuthenticated) throw new Error("Not authenticated");
      return getOperationalOverviewDashboard(client, signal);
    },
    enabled: isAuthenticated && !authLoading,
    staleTime: 60_000,
  });

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  const data = dashboardQuery.data;
  const clients = data?.clients ?? [];
  const lastSync = formatLastSyncDateTime(data?.lastSync?.finishedAt, locale);
  const singleClient = clients.length <= 1;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("operationalOverview.title")}
        subtitle={t("operationalOverview.subtitle")}
        dataAsOfLabel={lastSync ? t("operationalOverview.lastSync") : undefined}
        dataAsOf={lastSync || undefined}
        actions={
          data ? (
          <label className="block text-[13px] font-semibold text-cabina-t2">
            <span className="mb-1 flex items-center gap-1.5">
              <Filter className="h-3.5 w-3.5" aria-hidden />
              {t("operationalOverview.clientFilterLabel")}
            </span>
            {singleClient ? (
              <input value={clients[0] ?? "All"} disabled className="h-8 rounded-lg border border-cabina-b2 bg-cabina-s2 px-3 text-[13px] text-cabina-t2" />
            ) : (
              <select
                value={data.selectedClient ?? client}
                onChange={(event) => setClient(event.target.value)}
                disabled={dashboardQuery.isFetching}
                className={`h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`}
              >
                {clients.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            )}
          </label>
          ) : null
        }
      />
      {dashboardQuery.isLoading && !data ? <BlockSkeleton /> : null}
      {dashboardQuery.error && !data ? (
        <ErrorState
          title={t("operationalOverview.loadError")}
          detail={dashboardQuery.error instanceof Error ? dashboardQuery.error.message : t("operationalOverview.loadError")}
          retryLabel={t("operationalOverview.retry")}
          onRetry={() => void dashboardQuery.refetch()}
        />
      ) : null}
      {data ? (
        <div className={dashboardQuery.isFetching ? "opacity-70 transition-opacity" : "transition-opacity"}>
          <OperationalHourlyViewPanel client={client} enabled={isAuthenticated && !authLoading} sections={data.sections} />
        </div>
      ) : null}
    </div>
  );
}
