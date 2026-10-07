"use client";

import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function RatesModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <ModulePageHeader kicker={t("sidebar.rates")} title={t("rates.title")} subtitle={t("rates.subtitle")} />
      {children}
    </div>
  );
}
