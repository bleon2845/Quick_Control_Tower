"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import type { useRatesDesk } from "@/features/rates/hooks/use-rates-desk";
import { Button } from "@/shared/ui/button";
import { SectionTitle } from "@/shared/ui/section-title";

type Desk = ReturnType<typeof useRatesDesk>;

export function CarrierValidationSection({ desk }: { desk: Desk }) {
  const { t } = useTranslation();
  return (
    <section className="mt-6">
      <SectionTitle title={t("rates.sections.carrier")} />
      <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
        <Button variant="secondary" busy={desk.fedexLoading} onClick={() => void desk.handleFedexValidate()}>
          {t("rates.validateFedex")}
        </Button>
        {desk.fedexMessage ? (
          <p className={`mt-3 text-[13px] ${desk.fedexMessage === t("rates.fedexFound") ? "text-cabina-pos" : "text-cabina-warn"}`}>{desk.fedexMessage}</p>
        ) : null}
        {desk.fedexError ? <p className="cabina-error mt-3 rounded-lg border px-3 py-2 text-[13px]" role="alert">{desk.fedexError}</p> : null}
      </div>
    </section>
  );
}
