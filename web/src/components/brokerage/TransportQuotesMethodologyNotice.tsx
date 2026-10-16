"use client";

import { Info } from "lucide-react";
import OperationalOverviewDisclosure from "@/components/operational-overview/OperationalOverviewDisclosure";
import { useTranslation } from "@/i18n/LanguageProvider";

/** Expandable methodology: how Quotes join to Primus shipments / QuickApp services. */
export default function TransportQuotesMethodologyNotice() {
  const { t } = useTranslation();

  return (
    <OperationalOverviewDisclosure
      title={t("brokerage.quotes.methodologyTitle")}
      icon={<Info className="h-5 w-5" aria-hidden />}
      tone="sky"
    >
      <div className="space-y-4">
        <div>
          <p className="mb-1 font-semibold text-ledger-ink">
            {t("brokerage.quotes.methodologyIntroTitle")}
          </p>
          <p>{t("brokerage.quotes.methodologyIntroBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">
            {t("brokerage.quotes.methodologyPrimusTitle")}
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>{t("brokerage.quotes.methodologyPrimusJoin")}</li>
            <li>{t("brokerage.quotes.methodologyPrimusStatus")}</li>
            <li>{t("brokerage.quotes.methodologyPrimusService")}</li>
            <li>{t("brokerage.quotes.methodologyPrimusDuplicates")}</li>
            <li>{t("brokerage.quotes.methodologyPrimusCards")}</li>
          </ul>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">
            {t("brokerage.quotes.methodologyQuickAppTitle")}
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>{t("brokerage.quotes.methodologyQuickAppJoin")}</li>
            <li>{t("brokerage.quotes.methodologyQuickAppStatus")}</li>
            <li>{t("brokerage.quotes.methodologyQuickAppService")}</li>
          </ul>
        </div>
      </div>
    </OperationalOverviewDisclosure>
  );
}
