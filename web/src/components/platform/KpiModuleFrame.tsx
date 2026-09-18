"use client";

import { Building2 } from "lucide-react";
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
      <div className="mb-8 border-b border-quick-yellow/20 pb-6">
        <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
          {t("sidebar.customerKpi")}
        </div>
        <h1 className="font-display text-3xl font-bold text-white">{t(titleKey)}</h1>
        <p className="mt-2 max-w-3xl text-quick-gray-light">{t(subtitleKey)}</p>
        {isClient && user?.clientShortname && (
          <p className="mt-4 inline-flex items-center gap-2 rounded-lg border border-quick-yellow/25 bg-quick-black px-3 py-2 text-sm text-quick-yellow">
            <Building2 className="h-4 w-4" />
            {t("kpi.clientScope")}: <strong>{user.clientShortname}</strong>
          </p>
        )}
      </div>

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
