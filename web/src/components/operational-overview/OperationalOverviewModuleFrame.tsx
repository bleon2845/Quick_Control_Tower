"use client";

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
      <div className="mb-8 border-b border-quick-yellow/20 pb-6">
        <div className="min-w-0">
          <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
            {t("sidebar.operationalOverview")}
          </div>
          <h1 className="font-display text-3xl font-bold text-white">
            {t("operationalOverview.title")}
          </h1>
        </div>
      </div>
      {children}
    </div>
  );
}
