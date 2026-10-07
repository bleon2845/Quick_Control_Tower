"use client";

import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewModuleFrameProps = {
  children: React.ReactNode;
};

export default function OperationalOverviewModuleFrame({
  children,
}: OperationalOverviewModuleFrameProps) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.operationalOverview")}
        title={t("operationalOverview.title")}
        subtitle={t("operationalOverview.subtitle")}
      />
      {children}
    </div>
  );
}
