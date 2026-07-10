"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import OperationalOverviewSectionView from "@/components/operational-overview/OperationalOverviewSection";
import { apiGetOperationalOverviewDashboard } from "@/lib/api";
import { formatNumber } from "@/lib/kpiFormat";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function OperationalOverviewDashboard() {
  const { token, user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const { t } = useTranslation();

  const dashboardQuery = useQuery({
    queryKey: ["operational-overview", "dashboard"],
    queryFn: ({ signal }) => {
      if (!token) throw new Error("Not authenticated");
      return apiGetOperationalOverviewDashboard(token, signal);
    },
    enabled: Boolean(token) && !authLoading,
    staleTime: 60_000,
  });

  if (!authLoading && user?.userType === "client") {
    router.replace("/platform");
    return null;
  }

  if (dashboardQuery.isLoading && !dashboardQuery.data) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-quick-yellow border-t-transparent" />
      </div>
    );
  }

  if (dashboardQuery.error && !dashboardQuery.data) {
    return (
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
    );
  }

  const data = dashboardQuery.data;
  if (!data) return null;

  const lastSyncLabel = data.lastSync?.finishedAt
    ? new Date(data.lastSync.finishedAt).toLocaleString()
    : null;

  return (
    <div
      className={
        dashboardQuery.isFetching
          ? "opacity-70 transition-opacity"
          : "opacity-100 transition-opacity"
      }
    >
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-quick-gray-light">
          {t("operationalOverview.totalOrders")}:{" "}
          <span className="font-semibold text-white">{formatNumber(data.totalOrders)}</span>
        </p>
        <div className="flex items-center gap-3">
          {lastSyncLabel ? (
            <p className="text-xs text-quick-gray-light">
              {t("operationalOverview.lastSync")}: {lastSyncLabel}
            </p>
          ) : null}
          <button
            type="button"
            onClick={() => dashboardQuery.refetch()}
            className="btn-secondary text-xs"
            disabled={dashboardQuery.isFetching}
          >
            {t("operationalOverview.refresh")}
          </button>
        </div>
      </div>

      {data.sections.map((section) => (
        <OperationalOverviewSectionView key={section.key} section={section} />
      ))}

      <p className="mt-2 text-xs text-quick-gray-light">{t("operationalOverview.colorLegend")}</p>
    </div>
  );
}
