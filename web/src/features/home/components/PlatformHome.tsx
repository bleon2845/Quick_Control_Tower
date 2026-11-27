"use client";

import { useEffect, useMemo } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, Building2, Container, DollarSign, Package, Settings, Warehouse, type LucideIcon } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetEtlStatus } from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { visibleModules } from "@/features/platform/model/navigation";
import { PageHeader } from "@/shared/ui/page-header";
import { SectionTitle } from "@/shared/ui/section-title";
import { StatusBadge, type BadgeTone } from "@/shared/ui/status-badge";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import type { EtlHealth } from "@/types/etl-status";

const MODULE_ICONS: Record<string, LucideIcon> = {
  transport: Container,
  warehouse: Warehouse,
  commercial: BarChart3,
  finance: DollarSign,
  rates: Package,
  settings: Settings,
};

const HEALTH_TONE: Record<EtlHealth, BadgeTone> = {
  ok: "pos",
  stale: "warn",
  error: "neg",
  never_run: "n",
};

export default function PlatformHome() {
  const { t, locale } = useTranslation();
  const { user, canAccessPath, hasPermission } = useAuth();
  const router = useRouter();
  const fullAccess = Boolean(user?.features?.fullAccess || user?.profile?.name === "company_admin");
  const canSeeEtl = hasPermission("users");

  useEffect(() => {
    if (user?.userType === "client") router.replace("/platform/customer-kpi/inbound");
  }, [router, user]);

  const modules = useMemo(
    () => visibleModules({ isClient: user?.userType === "client", fullAccess, canAccessPath }).filter((module) => module.id !== "home"),
    [canAccessPath, fullAccess, user?.userType],
  );

  const statusQuery = useQuery({
    queryKey: ["etl-status"],
    queryFn: () => apiGetEtlStatus(),
    enabled: Boolean(user && canSeeEtl),
    refetchInterval: 60_000,
  });

  if (!user) return null;

  const profileName = locale === "en" ? user.profile.displayNameEn : user.profile.displayNameEs;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader title={`${t("dashboard.welcome")}, ${user.email}`} subtitle={`${t("dashboard.profile")}: ${profileName}`} />
      {user.userType === "client" && user.clientShortname ? (
        <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-cabina-b2 bg-cabina-s1 px-3 py-1 text-[12px] font-medium text-cabina-t1">
          <Building2 className="h-3.5 w-3.5" aria-hidden />
          {t("dashboard.company")}: {user.clientShortname}
        </p>
      ) : null}

      <section>
        <SectionTitle title={t("dashboard.modulesTitle")} />
        {modules.length === 0 ? <EmptyState title={t("dashboard.noAccess")} detail={t("dashboard.yourModules")} /> : null}
        {modules.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {modules.map((module) => {
              const Icon = MODULE_ICONS[module.id];
              return (
                <Link
                  key={module.id}
                  href={module.href}
                  className={`flex min-h-[84px] items-start gap-3 rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card hover:-translate-y-0.5 hover:border-cabina-y ${cabinaFocus}`}
                >
                  {Icon ? (
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-cabina-s3 text-cabina-t1">
                      <Icon className="h-[15px] w-[15px]" aria-hidden />
                    </span>
                  ) : null}
                  <span>
                    <span className="block text-[13.5px] font-semibold text-cabina-t1">{t(module.labelKey)}</span>
                    <span className="mt-1 block text-[12.5px] text-cabina-t2">{t(module.descriptionKey)}</span>
                  </span>
                </Link>
              );
            })}
          </div>
        ) : null}
      </section>

      {canSeeEtl ? (
        <section className="mt-6">
          <SectionTitle title={t("dashboard.freshnessTitle")} href="/platform/settings/etl-status" linkLabel={t("dashboard.freshnessOpen")} />
          {statusQuery.isLoading ? <BlockSkeleton /> : null}
          {statusQuery.isError ? (
            <ErrorState
              title={t("etlStatus.loadError")}
              detail={statusQuery.error instanceof Error ? statusQuery.error.message : t("etlStatus.loadError")}
              retryLabel={t("etlStatus.retry")}
              onRetry={() => void statusQuery.refetch()}
            />
          ) : null}
          {statusQuery.data ? (
            <ul className="divide-y divide-cabina-b1 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
              {statusQuery.data.pipelines.map((pipeline) => (
                <li key={pipeline.pipeline} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <span className="text-[13.5px] font-semibold text-cabina-t1">{locale === "en" ? pipeline.labelEn : pipeline.labelEs}</span>
                  <span className="flex flex-wrap items-center gap-3">
                    <StatusBadge label={t(`etlStatus.health.${pipeline.health}`)} tone={HEALTH_TONE[pipeline.health]} />
                    <span className="text-[12.5px] text-cabina-t2">
                      {formatLastSyncDateTime(pipeline.lastSuccess?.finishedAt, locale) ?? t("etlStatus.neverRun")}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
