"use client";

import { Download } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { RatesJobProgress } from "@/features/rates/components/RatesJobProgress";
import { RatesPreviewTable } from "@/features/rates/components/RatesPreviewTable";
import { Button } from "@/shared/ui/button";
import { SectionTitle } from "@/shared/ui/section-title";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import type { CarrierFilter } from "@/types/rates";

type Desk = ReturnType<typeof useRatesDesk>;

export function RunQuotesSection({ desk }: { desk: Desk }) {
  const { t } = useTranslation();

  return (
    <section className="mt-6">
      <SectionTitle title={t("rates.sections.quotes")} />
      <div className="space-y-4 rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
        <SegmentedControl
          label={t("rates.carrierFilter")}
          value={desk.carrierFilter}
          options={[
            { id: "Todos", label: t("rates.carrierAll") },
            { id: "FedEx", label: "FedEx" },
          ]}
          onChange={(id) => desk.setCarrierFilter(id as CarrierFilter)}
        />
        <p className="text-[13px] text-cabina-t2">{t("rates.weeklyHint")}</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" disabled={desk.busy != null || !desk.preview || !desk.selectedFile} onClick={() => desk.setConfirm("immediate")}>
            {t("rates.runImmediate")}
          </Button>
          <Button variant="secondary" disabled={desk.busy != null} onClick={() => desk.setConfirm("weekly")}>
            {t("rates.runWeekly")}
          </Button>
        </div>
        <RatesJobProgress desk={desk} kind="immediate" />
        <RatesJobProgress desk={desk} kind="weekly" />
        {desk.errorOwner === "immediate" || desk.errorOwner === "weekly" ? (
          desk.actionError ? <p className="cabina-error rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.actionError}</p> : null
        ) : null}
        {desk.weeklyMessage ? <p className="text-[13px] text-cabina-pos">{desk.weeklyMessage}</p> : null}
        {desk.immediateResult ? (
          <div className="space-y-3 border-t border-cabina-b1 pt-4">
            <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("rates.resultTitle")}</h3>
            <p className="text-[13px] text-cabina-t2">{t("rates.savedRun").replace("{runId}", String(desk.immediateResult.runId))}</p>
            <RatesPreviewTable
              rows={desk.immediateResult.preview}
              columns={desk.immediateResult.preview[0] ? Object.keys(desk.immediateResult.preview[0]) : []}
            />
            <Button
              variant="secondary"
              icon={<Download className="h-[15px] w-[15px]" aria-hidden />}
              busy={desk.exportingId === desk.immediateResult.runId}
              onClick={() => void desk.exportRun(desk.immediateResult!.runId, desk.immediateResult!.exportFilename)}
            >
              {t("rates.downloadResult")}
            </Button>
          </div>
        ) : null}
      </div>
    </section>
  );
}
