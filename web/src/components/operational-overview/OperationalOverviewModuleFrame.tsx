"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewModuleFrameProps = {
  children: React.ReactNode;
  lastSyncLabel?: string | null;
};

export default function OperationalOverviewModuleFrame({
  children,
  lastSyncLabel,
}: OperationalOverviewModuleFrameProps) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <div className="mb-8 border-b border-quick-yellow/20 pb-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
              {t("sidebar.operationalOverview")}
            </div>
            <h1 className="font-display text-3xl font-bold text-white">
              {t("operationalOverview.title")}
            </h1>
          </div>
          {lastSyncLabel ? (
            <p className="shrink-0 pt-1 text-xs text-quick-gray-light sm:text-sm">
              {t("operationalOverview.lastSync")}: {lastSyncLabel}
            </p>
          ) : null}
        </div>
      </div>
      {children}
    </div>
  );
}
