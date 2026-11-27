"use client";

import { CalendarClock, Database, Zap } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatCount, formatRatesStamp, latestRun } from "@/features/rates/model/format";
import { useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { CarrierValidationSection } from "@/features/rates/components/CarrierValidationSection";
import { MasterRatesSection } from "@/features/rates/components/MasterRatesSection";
import { RatesConfirmDialog } from "@/features/rates/components/RatesConfirmDialog";
import { RecentRunsSection } from "@/features/rates/components/RecentRunsSection";
import { RunQuotesSection } from "@/features/rates/components/RunQuotesSection";
import { PageHeader } from "@/shared/ui/page-header";
import { KpiCard, KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { ErrorState } from "@/shared/ui/state-message";

export default function RatesDesk() {
  const { t, locale } = useTranslation();
  const desk = useRatesDesk();
  const runs = desk.metaQuery.data?.runs ?? [];
  const latest = runs[0] ?? null;
  const immediate = latestRun(runs, "immediate");
  const weekly = latestRun(runs, "weekly");
  const stamp = latest ? formatRatesStamp(latest.completedAt ?? latest.startedAt, locale) : undefined;
  const carrierLabel = desk.carrierFilter === "Todos" ? t("rates.carrierAll") : "FedEx";
  const confirmCopy = {
    master: {
      title: t("rates.confirmReplaceTitle"),
      body: t("rates.confirmReplaceBody").replace("{n}", formatCount(desk.preview?.rowCount ?? 0, locale)),
      confirm: t("rates.updateMaster"),
    },
    immediate: {
      title: t("rates.confirmImmediateTitle"),
      body: t("rates.confirmImmediateBody").replace("{carrier}", carrierLabel).replace("{file}", desk.selectedFile?.name ?? ""),
      confirm: t("rates.runImmediate"),
    },
    weekly: {
      title: t("rates.confirmWeeklyTitle"),
      body: t("rates.confirmWeeklyBody").replace("{carrier}", carrierLabel),
      confirm: t("rates.runWeekly"),
    },
  }[desk.confirm ?? "weekly"];

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("rates.title")}
        subtitle={t("rates.subtitle")}
        dataAsOfLabel={stamp ? t("platformChrome.dataAsOf") : undefined}
        dataAsOf={stamp}
      />
      {desk.metaQuery.isLoading ? (
        <div className="grid w-full grid-flow-col auto-cols-[minmax(12rem,1fr)] gap-3 overflow-x-auto">
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
        </div>
      ) : null}
      {desk.metaQuery.isError ? (
        <ErrorState
          title={t("rates.dbError")}
          detail={desk.metaQuery.error instanceof Error ? desk.metaQuery.error.message : t("rates.dbError")}
          retryLabel={t("rates.retry")}
          onRetry={() => void desk.metaQuery.refetch()}
        />
      ) : null}
      {desk.metaQuery.data ? (
        <>
          <div className="overflow-x-auto">
            <div className="grid w-max min-w-full grid-flow-col auto-cols-[minmax(12rem,1fr)] gap-3">
              <KpiCard
                highlighted
                icon={Database}
                label={t("rates.masterRows")}
                value={formatCount(desk.metaQuery.data.masterRowCount, locale)}
                footnote={desk.metaQuery.data.masterRowCount === 0 ? t("rates.emptyMasterNext") : ""}
              />
              <KpiCard
                icon={Zap}
                label={t("rates.kpiImmediate")}
                value={immediate ? formatRatesStamp(immediate.completedAt ?? immediate.startedAt, locale) : "—"}
                footnote={immediate ? immediate.status : t("rates.kpiNone")}
              />
              <KpiCard
                icon={CalendarClock}
                label={t("rates.kpiWeekly")}
                value={weekly ? formatRatesStamp(weekly.completedAt ?? weekly.startedAt, locale) : "—"}
                footnote={weekly ? weekly.status : t("rates.kpiNone")}
              />
            </div>
          </div>
          <MasterRatesSection desk={desk} />
          <RunQuotesSection desk={desk} />
          <CarrierValidationSection desk={desk} />
          <RecentRunsSection desk={desk} />
        </>
      ) : null}
      <RatesConfirmDialog
        open={desk.confirm != null}
        title={confirmCopy.title}
        body={confirmCopy.body}
        confirmLabel={confirmCopy.confirm}
        cancelLabel={t("rates.cancel")}
        closeLabel={t("rates.close")}
        onConfirm={() => void desk.confirmAction()}
        onClose={() => desk.setConfirm(null)}
      />
    </div>
  );
}
