"use client";

import { Info } from "lucide-react";
import OperationalOverviewDisclosure from "@/components/operational-overview/OperationalOverviewDisclosure";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function OperationalOverviewMethodologyNotice() {
  const { t } = useTranslation();

  return (
    <OperationalOverviewDisclosure
      title={t("operationalOverview.pageSpecificationsTitle")}
      icon={<Info className="h-5 w-5" aria-hidden />}
      tone="sky"
    >
      <div className="space-y-4">
        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("operationalOverview.timezoneNoticeTitle")}</p>
          <p>{t("operationalOverview.timezoneNoticeShort")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("operationalOverview.methodologyPriorityTitle")}</p>
          <p>{t("operationalOverview.methodologyPriorityIntro")}</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>{t("operationalOverview.methodologyPriorityUrgent")}</li>
            <li>{t("operationalOverview.methodologyPriorityOne")}</li>
            <li>{t("operationalOverview.methodologyPriorityTwo")}</li>
            <li>{t("operationalOverview.methodologyPriorityThree")}</li>
            <li>{t("operationalOverview.methodologyPriorityBenecasa")}</li>
            <li>{t("operationalOverview.methodologyPriorityColors")}</li>
          </ul>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("operationalOverview.methodologyWaitingTitle")}</p>
          <p>{t("operationalOverview.methodologyWaitingBody")}</p>
        </div>

        <div>
          <p className="mb-1 font-semibold text-ledger-ink">{t("operationalOverview.methodologyPickingTitle")}</p>
          <p>{t("operationalOverview.methodologyPickingBody")}</p>
        </div>
      </div>
    </OperationalOverviewDisclosure>
  );
}
