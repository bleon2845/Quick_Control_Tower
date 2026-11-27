"use client";

import { useEffect, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Clock3, CircleDashed } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetEtlRuns, apiGetEtlStatus } from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import { formatDuration, formatRows, HEALTH_TONE, runTone, truncateError } from "@/features/etl-status/model/format";
import { PageHeader } from "@/shared/ui/page-header";
import { SectionTitle } from "@/shared/ui/section-title";
import { KpiCard, KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { StatusBadge } from "@/shared/ui/status-badge";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import type { EtlHealth, EtlRun } from "@/types/etl-status";

const REFRESH_MS = 60_000;
const RUN_WINDOW_DAYS = 3;

function runKey(run: EtlRun): string {
  if (run.id != null) return String(run.id);
  return `${run.pipeline ?? "run"}-${run.startedAt ?? run.finishedAt ?? "open"}`;
}

export default function EtlStatusDesk() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const canManage = hasPermission("users");

  useEffect(() => {
    if (user && !canManage) router.replace("/platform");
  }, [canManage, router, user]);

  const statusQuery = useQuery({
    queryKey: ["etl-status"],
    queryFn: () => apiGetEtlStatus(),
    enabled: Boolean(isAuthenticated && canManage),
    refetchInterval: REFRESH_MS,
  });
  const runsQuery = useQuery({
    queryKey: ["etl-runs", RUN_WINDOW_DAYS],
    queryFn: () => apiGetEtlRuns(RUN_WINDOW_DAYS),
    enabled: Boolean(isAuthenticated && canManage),
    refetchInterval: REFRESH_MS,
  });

  const pipelines = statusQuery.data?.pipelines ?? [];
  const runs = runsQuery.data?.runs ?? [];
  const counts = useMemo(() => {
    const tally: Record<EtlHealth, number> = { ok: 0, stale: 0, error: 0, never_run: 0 };
    for (const pipeline of pipelines) tally[pipeline.health] += 1;
    return tally;
  }, [pipelines]);
  const labels = useMemo(() => {
    const map = new Map<string, string>();
    for (const pipeline of pipelines) map.set(pipeline.pipeline, locale === "en" ? pipeline.labelEn : pipeline.labelEs);
    return map;
  }, [locale, pipelines]);

  if (!user || !canManage) return <BlockSkeleton />;

  const updatedAt = Math.max(statusQuery.dataUpdatedAt, runsQuery.dataUpdatedAt);
  const updatedLabel = updatedAt > 0 ? formatLastSyncDateTime(new Date(updatedAt).toISOString(), locale) : undefined;
  const refreshing = (statusQuery.isFetching || runsQuery.isFetching) && !statusQuery.isLoading;
  const loadError = statusQuery.error ?? runsQuery.error;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("etlStatus.title")}
        subtitle={refreshing ? t("etlStatus.refreshing") : t("etlStatus.subtitle")}
        dataAsOfLabel={updatedLabel ? t("platformChrome.dataAsOf") : undefined}
        dataAsOf={updatedLabel ?? undefined}
      />
      {loadError ? (
        <ErrorState
          title={t("etlStatus.loadError")}
          detail={loadError instanceof Error ? loadError.message : t("etlStatus.loadError")}
          retryLabel={t("etlStatus.retry")}
          onRetry={() => {
            void statusQuery.refetch();
            void runsQuery.refetch();
          }}
        />
      ) : null}
      {statusQuery.isLoading ? (
        <div className="grid w-full grid-flow-col auto-cols-[minmax(12rem,1fr)] gap-3 overflow-x-auto">
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
        </div>
      ) : (
        <div className="overflow-x-auto">
          <div className="grid w-max min-w-full grid-flow-col auto-cols-[minmax(12rem,1fr)] gap-3">
            <KpiCard highlighted icon={CheckCircle2} label={t("etlStatus.health.ok")} value={String(counts.ok)} footnote="" />
            <KpiCard icon={Clock3} label={t("etlStatus.health.stale")} value={String(counts.stale)} footnote="" />
            <KpiCard icon={AlertTriangle} label={t("etlStatus.health.error")} value={String(counts.error)} footnote="" />
            <KpiCard icon={CircleDashed} label={t("etlStatus.health.never_run")} value={String(counts.never_run)} footnote="" />
          </div>
        </div>
      )}

      <section className="mt-6">
        <SectionTitle title={t("etlStatus.sourcesTitle")} />
        <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
          {statusQuery.isLoading ? <BlockSkeleton /> : null}
          {!statusQuery.isLoading && pipelines.length === 0 ? <EmptyState title={t("etlStatus.neverRun")} detail={t("etlStatus.runsHint")} /> : null}
          {pipelines.length > 0 ? (
            <div className="max-h-[360px] overflow-auto">
              <table className="finance-cabina-table w-full border-collapse text-left text-[13px]">
                <thead>
                  <tr>
                    {[t("etlStatus.columns.pipeline"), t("etlStatus.columns.status"), t("etlStatus.columns.lastSuccess"), t("etlStatus.columns.rows"), t("etlStatus.columns.interval")].map((header) => (
                      <th key={header} className="h-9 whitespace-nowrap px-3 text-left text-[12px] font-semibold">{header}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {pipelines.map((pipeline) => (
                    <tr key={pipeline.pipeline} className="border-b border-cabina-b1 last:border-0">
                      <td className="h-11 whitespace-nowrap px-3 font-medium text-cabina-t1">{locale === "en" ? pipeline.labelEn : pipeline.labelEs}</td>
                      <td className="whitespace-nowrap px-3"><StatusBadge label={t(`etlStatus.health.${pipeline.health}`)} tone={HEALTH_TONE[pipeline.health]} /></td>
                      <td className="whitespace-nowrap px-3 text-cabina-t1">{formatLastSyncDateTime(pipeline.lastSuccess?.finishedAt, locale) ?? t("etlStatus.neverRun")}</td>
                      <td className="whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{pipeline.lastSuccess ? formatRows(pipeline.lastSuccess.rowsUpserted, locale) : "—"}</td>
                      <td className="whitespace-nowrap px-3 text-right tabular-nums text-cabina-t1">{t("etlStatus.everyHours").replace("{n}", String(pipeline.intervalHours))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      </section>

      <section className="mt-6">
        <SectionTitle title={t("etlStatus.runsTitle")} />
        <p className="mb-2 text-[12.5px] text-cabina-t2">{t("etlStatus.runsHint")}</p>
        <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
          {runsQuery.isLoading ? <BlockSkeleton /> : null}
          {!runsQuery.isLoading && runs.length === 0 ? <EmptyState title={t("etlStatus.emptyRuns")} detail={t("etlStatus.runsHint")} /> : null}
          {runs.length > 0 ? (
            <div className="max-h-[360px] overflow-auto">
              <table className="finance-cabina-table w-full border-collapse text-left text-[13px]">
                <thead>
                  <tr>
                    {[t("etlStatus.columns.id"), t("etlStatus.columns.pipeline"), t("etlStatus.columns.status"), t("etlStatus.columns.started"), t("etlStatus.columns.finished"), t("etlStatus.columns.duration"), t("etlStatus.columns.rows"), t("etlStatus.columns.triggeredBy"), t("etlStatus.columns.error")].map((header) => (
                      <th key={header} className="h-9 whitespace-nowrap px-3 text-left text-[12px] font-semibold">{header}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {runs.map((run) => {
                    const statusKey = run.status === "success" || run.status === "error" || run.status === "running" ? `etlStatus.runStatus.${run.status}` : "";
                    const errorText = run.errorMessage?.trim() ?? "";
                    const trigger = !run.triggeredBy ? "—" : run.triggeredBy === "scheduler" || run.triggeredBy === "manual" ? t(`etlStatus.triggered.${run.triggeredBy}`) : run.triggeredBy;
                    return (
                      <tr key={runKey(run)} className="border-b border-cabina-b1 last:border-0">
                        <td className="h-11 whitespace-nowrap px-3 font-mono text-[12px] text-cabina-t1">{run.id ?? "—"}</td>
                        <td className="whitespace-nowrap px-3 text-cabina-t1">{labels.get(run.pipeline ?? "") ?? run.pipeline ?? "—"}</td>
                        <td className="whitespace-nowrap px-3"><StatusBadge label={statusKey ? t(statusKey) : run.status || "—"} tone={runTone(run.status)} /></td>
                        <td className="whitespace-nowrap px-3 text-cabina-t1">{formatLastSyncDateTime(run.startedAt, locale) ?? "—"}</td>
                        <td className="whitespace-nowrap px-3 text-cabina-t1">{formatLastSyncDateTime(run.finishedAt, locale) ?? "—"}</td>
                        <td className="whitespace-nowrap px-3 text-right tabular-nums text-cabina-t1">{formatDuration(run.startedAt, run.finishedAt)}</td>
                        <td className="whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{formatRows(run.rowsUpserted, locale)}</td>
                        <td className="whitespace-nowrap px-3 text-cabina-t1">{trigger}</td>
                        <td className="max-w-[16rem] truncate px-3 text-[12px] text-cabina-t2" title={errorText || undefined}>{errorText ? truncateError(errorText) : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
}
