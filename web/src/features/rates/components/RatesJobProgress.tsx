"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { formatCount, progressPct } from "@/features/rates/model/format";
import type { RatesBusy, useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { ProgressBar } from "@/shared/ui/progress-bar";

type Desk = ReturnType<typeof useRatesDesk>;

export function RatesJobProgress({ desk, kind }: { desk: Desk; kind: Exclude<RatesBusy, null> }) {
  const { t, locale } = useTranslation();
  if (desk.busy !== kind || !desk.progress) return null;
  const pct = progressPct(desk.progress.done, desk.progress.total);
  const countLabel = `${formatCount(desk.progress.done, locale)} / ${formatCount(desk.progress.total, locale)} (${formatCount(pct, locale)}%)`;
  return (
    <div className="mt-4">
      <ProgressBar
        done={desk.progress.done}
        total={desk.progress.total}
        message={desk.progress.message}
        label={t("rates.progressLabel")}
        countLabel={countLabel}
      />
    </div>
  );
}
