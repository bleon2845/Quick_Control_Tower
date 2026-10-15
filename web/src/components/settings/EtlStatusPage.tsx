"use client";

import { useEffect, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Activity, AlertCircle, Loader2 } from "lucide-react";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { apiGetEtlRuns, apiGetEtlStatus } from "@/lib/api";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";
import type { EtlHealth, EtlPipelineStatus, EtlRun } from "@/types/etl-status";

const REFRESH_MS = 60_000;
const RUN_WINDOW_DAYS = 3;

const HEALTH_DOT: Record<EtlHealth, string> = {
  ok: "bg-emerald-500",
  stale: "bg-amber-400",
  error: "bg-red-500",
  never_run: "bg-neutral-400",
};

const HEALTH_TEXT: Record<EtlHealth, string> = {
  ok: "text-emerald-400",
  stale: "text-amber-300",
  error: "text-red-400",
  never_run: "text-quick-gray-light",
};

function pipelineName(pipeline: EtlPipelineStatus, locale: string): string {
  return locale === "en" ? pipeline.labelEn : pipeline.labelEs;
}

function formatRows(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "es" ? "es-CO" : "en-US").format(value);
}

function truncateError(value: string, max = 72): string {
  if (value.length <= max) return value;
  return `${value.slice(0, max - 1)}…`;
}

function runStatusKey(status: string): string {
  if (status === "success" || status === "error" || status === "running") {
    return `etlStatus.runStatus.${status}`;
  }
  return "";
}

function runBadgeClass(status: string): string {
  if (status === "success") return "bg-emerald-500/15 text-emerald-400";
  if (status === "error") return "bg-red-500/15 text-red-400";
  if (status === "running") return "bg-amber-400/15 text-amber-300";
  return "bg-black/5 text-quick-gray-light";
}

export default function EtlStatusPage() {
  const { isAuthenticated, user, hasPermission } = useAuth();
  const { t, locale } = useTranslation();
  const router = useRouter();
  const canManage = hasPermission("users");

  useEffect(() => {
    if (user && !canManage) {
      router.replace("/platform");
    }
  }, [user, canManage, router]);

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

  const labels = useMemo(() => {
    const map = new Map<string, string>();
    for (const pipeline of pipelines) {
      map.set(pipeline.pipeline, pipelineName(pipeline, locale));
    }
    return map;
  }, [pipelines, locale]);

  const counts = useMemo(() => {
    const tally: Record<EtlHealth, number> = { ok: 0, stale: 0, error: 0, never_run: 0 };
    for (const pipeline of pipelines) {
      tally[pipeline.health] += 1;
    }
    return tally;
  }, [pipelines]);

  if (!user || !canManage) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-quick-yellow" />
      </div>
    );
  }

  const updatedAt = Math.max(statusQuery.dataUpdatedAt, runsQuery.dataUpdatedAt);
  const updatedLabel =
    updatedAt > 0 ? formatLastSyncDateTime(new Date(updatedAt).toISOString(), locale) : null;
  const isRefreshing = (statusQuery.isFetching || runsQuery.isFetching) && !statusQuery.isLoading;
  const loadError = statusQuery.error ?? runsQuery.error;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ModulePageHeader
        kicker={t("sidebar.settings")}
        title={t("etlStatus.title")}
        subtitle={t("etlStatus.subtitle")}
        aside={
          updatedLabel ? (
            <p className="text-xs text-quick-gray-light">
              {isRefreshing ? t("etlStatus.refreshing") : t("etlStatus.updated")}
              <span className="mt-1 block text-white">{updatedLabel}</span>
            </p>
          ) : null
        }
      />

      {loadError ? (
        <div className="flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{loadError instanceof Error ? loadError.message : t("etlStatus.loadError")}</span>
        </div>
      ) : null}

      {statusQuery.isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="h-8 w-8 animate-spin text-quick-yellow" />
        </div>
      ) : (
        <>
          <div className="flex flex-wrap gap-2" aria-live="polite">
            {(Object.keys(counts) as EtlHealth[])
              .filter((health) => counts[health] > 0)
              .map((health) => (
                <span
                  key={health}
                  className={`inline-flex items-center gap-2 rounded-full border border-ledger-rule bg-white/60 px-3 py-1 text-xs font-medium ${HEALTH_TEXT[health]}`}
                >
                  <span className={`h-2 w-2 rounded-full ${HEALTH_DOT[health]}`} aria-hidden />
                  {counts[health]} {t(`etlStatus.health.${health}`)}
                </span>
              ))}
          </div>

          <ul className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {pipelines.map((pipeline) => {
              const when = formatLastSyncDateTime(pipeline.lastSuccess?.finishedAt, locale);
              const rows = pipeline.lastSuccess
                ? formatRows(pipeline.lastSuccess.rowsUpserted, locale)
                : null;
              const name = pipelineName(pipeline, locale);
              return (
                <li key={pipeline.pipeline} className="glass-card px-3 py-3">
                  <div className="flex items-start gap-2">
                    <span
                      className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${HEALTH_DOT[pipeline.health]}`}
                      aria-hidden
                    />
                    <div className="min-w-0">
                      <p className="text-sm font-medium leading-snug text-white">{name}</p>
                      <p className={`text-[11px] font-semibold uppercase tracking-wide ${HEALTH_TEXT[pipeline.health]}`}>
                        {t(`etlStatus.health.${pipeline.health}`)}
                      </p>
                    </div>
                  </div>
                  <p className="mt-2 text-xs text-quick-gray-light">
                    {when ?? t("etlStatus.neverRun")}
                  </p>
                  {rows != null ? (
                    <p className="mt-1 text-xs text-white">
                      {rows} {t("etlStatus.rows")}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </>
      )}

      <section className="glass-card overflow-hidden">
        <div className="flex items-center gap-2 border-b border-ledger-rule px-5 py-4">
          <Activity className="h-5 w-5 text-quick-yellow" />
          <div>
            <h2 className="font-semibold text-white">{t("etlStatus.runsTitle")}</h2>
            <p className="text-xs text-quick-gray-light">{t("etlStatus.runsHint")}</p>
          </div>
        </div>

        {runsQuery.isLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-quick-yellow" />
          </div>
        ) : runs.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-quick-gray-light">{t("etlStatus.emptyRuns")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ledger-rule text-[11px] uppercase tracking-wide text-quick-gray-light">
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.pipeline")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.status")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.started")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.finished")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.rows")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.triggeredBy")}</th>
                  <th className="px-4 py-3 font-medium">{t("etlStatus.columns.error")}</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <RunRow key={runKey(run)} run={run} locale={locale} label={labels.get(run.pipeline ?? "")} t={t} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function runKey(run: EtlRun): string {
  if (run.id != null) return String(run.id);
  return `${run.pipeline ?? "run"}-${run.startedAt ?? run.finishedAt ?? "open"}`;
}

function triggeredLabel(value: string | null, t: (key: string) => string): string {
  if (!value) return "—";
  if (value === "scheduler" || value === "manual") return t(`etlStatus.triggered.${value}`);
  return value;
}

function RunRow({
  run,
  locale,
  label,
  t,
}: {
  run: EtlRun;
  locale: string;
  label: string | undefined;
  t: (key: string) => string;
}) {
  const statusKey = runStatusKey(run.status);
  const errorText = run.errorMessage?.trim() ?? "";
  return (
    <tr className="border-b border-ledger-rule last:border-0">
      <td className="whitespace-nowrap px-4 py-2.5 text-white">{label ?? run.pipeline ?? "—"}</td>
      <td className="px-4 py-2.5">
        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${runBadgeClass(run.status)}`}>
          {statusKey ? t(statusKey) : run.status || "—"}
        </span>
      </td>
      <td className="whitespace-nowrap px-4 py-2.5 text-quick-gray-light">
        {formatLastSyncDateTime(run.startedAt, locale) ?? "—"}
      </td>
      <td className="whitespace-nowrap px-4 py-2.5 text-quick-gray-light">
        {formatLastSyncDateTime(run.finishedAt, locale) ?? "—"}
      </td>
      <td className="whitespace-nowrap px-4 py-2.5 text-white">{formatRows(run.rowsUpserted, locale)}</td>
      <td className="whitespace-nowrap px-4 py-2.5 text-quick-gray-light">{triggeredLabel(run.triggeredBy, t)}</td>
      <td
        className={`max-w-[16rem] px-4 py-2.5 text-xs ${errorText ? "text-red-400" : "text-quick-gray-light"}`}
        title={errorText || undefined}
      >
        {errorText ? truncateError(errorText) : "—"}
      </td>
    </tr>
  );
}
