"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import OperationalOverviewClientFilter from "@/components/operational-overview/OperationalOverviewClientFilter";
import OperationalOverviewModuleFrame from "@/components/operational-overview/OperationalOverviewModuleFrame";
import OperationalOverviewSectionView from "@/components/operational-overview/OperationalOverviewSection";
import OperationalOverviewSummarySection from "@/components/operational-overview/OperationalOverviewSummarySection";
import { apiGetOperationalOverviewDashboard } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

export default function OperationalOverviewDashboard() {
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t, locale } = useTranslation();
  const [client, setClient] = useState("All");

  const dashboardQuery = useQuery({
    queryKey: ["operational-overview", "dashboard", client],
    queryFn: ({ signal }) => {
      if (!isAuthenticated) throw new Error("Not authenticated");
      return apiGetOperationalOverviewDashboard(null, { client, signal });
    },
    enabled: isAuthenticated && !authLoading,
    staleTime: 60_000,
  });

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  if (dashboardQuery.isLoading && !dashboardQuery.data) {
    return (
      <OperationalOverviewModuleFrame>
        <div className="flex min-h-[40vh] items-center justify-center">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
        </div>
      </OperationalOverviewModuleFrame>
    );
  }

  if (dashboardQuery.error && !dashboardQuery.data) {
    return (
      <OperationalOverviewModuleFrame>
        <div className="glass-card p-6 text-center">
          <p className="text-red-300">
            {dashboardQuery.error instanceof Error
              ? dashboardQuery.error.message
              : t("operationalOverview.loadError")}
          </p>
          <button
            type="button"
            onClick={() => dashboardQuery.refetch()}
            className="btn-primary mt-4 text-sm"
          >
            {t("operationalOverview.retry")}
          </button>
        </div>
      </OperationalOverviewModuleFrame>
    );
  }

  const data = dashboardQuery.data;
  if (!data) return null;

  const lastSyncLabel = formatLastSyncDateTime(data.lastSync?.finishedAt, locale);

  return (
    <OperationalOverviewModuleFrame lastSyncLabel={lastSyncLabel}>
      <OperationalOverviewClientFilter
        clients={data.clients ?? ["All"]}
        value={data.selectedClient ?? client}
        onChange={setClient}
        disabled={dashboardQuery.isFetching}
      />
      <div
        className={
          dashboardQuery.isFetching ? "opacity-70 transition-opacity" : "opacity-100 transition-opacity"
        }
      >
        <OperationalOverviewSummarySection overview={data.overview} />

        {data.sections.map((section) => (
          <OperationalOverviewSectionView key={section.key} section={section} />
        ))}
      </div>
    </OperationalOverviewModuleFrame>
  );
}
