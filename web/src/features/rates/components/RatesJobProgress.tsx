"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { formatCount } from "@/features/rates/model/format";
import type { RatesBusy, useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { ProgressBar } from "@/shared/ui/progress-bar";

type Desk = ReturnType<typeof useRatesDesk>;

export function RatesJobProgress({ desk, kind }: { desk: Desk; kind: Exclude<RatesBusy, null> }) {
  const { t, locale } = useTranslation();
  if (desk.busy !== kind || !desk.progress) return null;
  const pct = desk.progress.pct;
  const pctLabel = pct == null ? "—" : `${formatCount(pct, locale)}%`;
  const countLabel = `${formatCount(desk.progress.done, locale)} / ${formatCount(desk.progress.total, locale)} (${pctLabel})`;
  return (
    <div className="mt-4">
      <ProgressBar
        pct={pct ?? null}
        message={desk.progress.message}
        label={t("rates.progressLabel")}
        countLabel={countLabel}
      />
    </div>
  );
}
