"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import ModulePageHeader from "@/components/platform/ModulePageHeader";

export default function BrokerageModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.brokerage")}
        title={t("brokerage.title")}
        subtitle={t("brokerage.subtitle")}
      />
      {children}
    </div>
  );
}
