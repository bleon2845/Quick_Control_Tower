"use client";

import { Download } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatCount } from "@/features/rates/model/format";
import type { useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { RatesJobProgress } from "@/features/rates/components/RatesJobProgress";
import { RatesPreviewTable } from "@/features/rates/components/RatesPreviewTable";
import { Button } from "@/shared/ui/button";
import { Field } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { BlockSkeleton } from "@/shared/ui/state-message";
import { SectionTitle } from "@/shared/ui/section-title";

type Desk = ReturnType<typeof useRatesDesk>;

export function MasterRatesSection({ desk }: { desk: Desk }) {
  const { t, locale } = useTranslation();

  return (
    <section className="mt-6">
      <SectionTitle title={t("rates.sections.master")} />
      <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
        {desk.metaQuery.data?.masterRowCount === 0 ? <p className="mb-3 text-[13px] text-cabina-t2">{t("rates.emptyMaster")}</p> : null}
        <p className="text-[13px] text-cabina-t2">{t("rates.templateHint")}</p>
        <div className="mt-3">
          <Button variant="secondary" icon={<Download className="h-[15px] w-[15px]" aria-hidden />} onClick={() => void desk.handleTemplateDownload()}>
            {t("rates.downloadTemplate")}
          </Button>
        </div>
        {desk.templateError ? <p className="cabina-error mt-3 rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.templateError}</p> : null}
        <div className="mt-4">
          <Field id="rates-file" label={t("rates.selectedFile")} hint={t("rates.uploadHint")}>
            <input
              id="rates-file"
              type="file"
              accept=".xlsx,.xls,.csv"
              className={`block w-full text-[13px] text-cabina-t1 file:mr-3 file:h-8 file:rounded-lg file:border file:border-cabina-b2 file:bg-cabina-s1 file:px-3 file:text-[13px] file:font-medium file:text-cabina-t1 ${cabinaFocus}`}
              onChange={(event) => void desk.handleFileChange(event.target.files?.[0] ?? null)}
            />
          </Field>
        </div>
        {desk.selectedFile ? <p className="mt-3 text-[13px] text-cabina-t2">{desk.selectedFile.name}</p> : null}
        {desk.previewLoading ? <BlockSkeleton /> : null}
        {desk.previewError ? <p className="cabina-error mt-3 rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.previewError}</p> : null}
        {desk.preview ? (
          <div className="mt-4 space-y-3">
            <p className="text-[13px] text-cabina-t1">
              {t("rates.rowCount")}: <strong className="tabular-nums">{formatCount(desk.preview.rowCount, locale)}</strong>
            </p>
            <RatesPreviewTable rows={desk.preview.preview} columns={desk.preview.columns} />
            <p className="cabina-tone-warn rounded-lg border px-3 py-2 text-[13px]">{t("rates.masterWarning")}</p>
            <Button variant="primary" disabled={desk.busy != null} onClick={() => desk.setConfirm("master")}>
              {t("rates.updateMaster")}
            </Button>
          </div>
        ) : null}
        <RatesJobProgress desk={desk} kind="master" />
        {desk.masterMessage ? <p className="mt-3 text-[13px] text-cabina-pos">{desk.masterMessage}</p> : null}
        {desk.errorOwner === "master" && desk.actionError ? (
          <p className="cabina-error mt-3 rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.actionError}</p>
        ) : null}
      </div>
    </section>
  );
}
