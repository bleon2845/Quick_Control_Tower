"use client";

import { Download } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatCount, formatRatesStamp, runStatusTone } from "@/features/rates/model/format";
import type { useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { Button } from "@/shared/ui/button";
import { SectionTitle } from "@/shared/ui/section-title";
import { StatusBadge } from "@/shared/ui/status-badge";
import { BlockSkeleton, EmptyState } from "@/shared/ui/state-message";

type Desk = ReturnType<typeof useRatesDesk>;

export function RecentRunsSection({ desk }: { desk: Desk }) {
  const { t, locale } = useTranslation();
  const runs = desk.metaQuery.data?.runs ?? [];
  const columns = [
    t("rates.columns.id"),
    t("rates.columns.type"),
    t("rates.columns.carrier"),
    t("rates.columns.status"),
    t("rates.columns.inputRows"),
    t("rates.columns.quoteRows"),
    t("rates.columns.started"),
    t("rates.columns.completed"),
    t("rates.columns.error"),
    t("rates.columns.export"),
  ];

  return (
    <section className="mt-6">
      <SectionTitle title={t("rates.sections.runs")} />
      <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
        {desk.metaQuery.isLoading ? <BlockSkeleton /> : null}
        {!desk.metaQuery.isLoading && runs.length === 0 ? (
          <EmptyState title={t("rates.noRuns")} detail={t("rates.emptyRunsNext")} />
        ) : null}
        {runs.length > 0 ? (
          <div className="max-h-[360px] overflow-auto">
            <table className="finance-cabina-table w-full border-collapse text-left text-[13px]">
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column} className="h-9 whitespace-nowrap px-3 text-left text-[12px] font-semibold">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id} className="border-b border-cabina-b1 last:border-0">
                    <td className="h-11 whitespace-nowrap px-3 font-mono text-[12px] text-cabina-t1">{run.id}</td>
                    <td className="whitespace-nowrap px-3 text-cabina-t1">{run.runType}</td>
                    <td className="whitespace-nowrap px-3 text-cabina-t1">{run.carrierFilter}</td>
                    <td className="whitespace-nowrap px-3">
                      <StatusBadge label={run.status} tone={runStatusTone(run.status)} />
                    </td>
                    <td className="whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{formatCount(run.inputRowCount, locale)}</td>
                    <td className="whitespace-nowrap px-3 text-right font-semibold tabular-nums text-cabina-t1">{formatCount(run.quoteRowCount, locale)}</td>
                    <td className="whitespace-nowrap px-3 text-cabina-t1">{formatRatesStamp(run.startedAt, locale)}</td>
                    <td className="whitespace-nowrap px-3 text-cabina-t1">{formatRatesStamp(run.completedAt, locale)}</td>
                    <td className="whitespace-nowrap px-3 text-cabina-t1">{run.errorMessage ?? ""}</td>
                    <td className="whitespace-nowrap px-3">
                      <Button
                        variant="secondary"
                        icon={<Download className="h-[15px] w-[15px]" aria-hidden />}
                        busy={desk.exportingId === run.id}
                        onClick={() => void desk.exportRun(run.id, `easypost_cotizacion_run_${run.id}.xlsx`)}
                      >
                        {t("rates.downloadRun")}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {desk.exportError ? <p className="cabina-error m-4 rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.exportError}</p> : null}
      </div>
    </section>
  );
}
