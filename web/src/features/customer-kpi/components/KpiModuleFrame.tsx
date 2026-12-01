"use client";

import { Building2 } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { PageHeader } from "@/shared/ui/page-header";

type KpiModuleFrameProps = {
  titleKey: "kpi.inbound.title" | "kpi.outbound.title" | "kpi.settings.title";
  subtitleKey: "kpi.inbound.subtitle" | "kpi.outbound.subtitle" | "kpi.settings.subtitle";
  dataAsOf?: string | null;
  children?: React.ReactNode;
};

export default function KpiModuleFrame({ titleKey, subtitleKey, dataAsOf, children }: KpiModuleFrameProps) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const isClient = user?.userType === "client";

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t(titleKey)}
        subtitle={t(subtitleKey)}
        dataAsOfLabel={dataAsOf ? t("kpi.dataAsOf") : undefined}
        dataAsOf={dataAsOf ?? undefined}
      />
      {isClient && user?.clientShortname ? (
        <p className="mb-3 flex items-center gap-2 text-[13px] text-cabina-t2">
          <Building2 className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          {t("kpi.clientScope")}: <strong className="font-semibold text-cabina-t1">{user.clientShortname}</strong>
        </p>
      ) : null}
      {children}
    </div>
  );
}
