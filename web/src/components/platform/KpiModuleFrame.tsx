"use client";

import { Building2 } from "lucide-react";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

type KpiModuleFrameProps = {
  titleKey: "kpi.inbound.title" | "kpi.outbound.title" | "kpi.settings.title";
  subtitleKey: "kpi.inbound.subtitle" | "kpi.outbound.subtitle" | "kpi.settings.subtitle";
  children?: React.ReactNode;
};

export default function KpiModuleFrame({ titleKey, subtitleKey, children }: KpiModuleFrameProps) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const isClient = user?.userType === "client";

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.customerKpi")}
        title={t(titleKey)}
        subtitle={
          <>
            {t(subtitleKey)}
            {isClient && user?.clientShortname ? (
              <span className="mt-3 flex items-center gap-2 text-[13px] text-ledger-ink-2">
                <Building2 className="h-4 w-4" strokeWidth={1.75} />
                {t("kpi.clientScope")}: <strong className="font-semibold text-ledger-ink">{user.clientShortname}</strong>
              </span>
            ) : null}
          </>
        }
      />

      {children ?? (
        <div className="glass-card p-8">
          <p className="text-quick-gray-light">{t("kpi.migrationNote")}</p>
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {["KPI cards", "On-time charts", "Detail tables"].map((label) => (
              <div
                key={label}
                className="rounded-xl border border-dashed border-white/10 bg-quick-black/50 p-6 text-center text-sm text-quick-gray-light"
              >
                {label}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
