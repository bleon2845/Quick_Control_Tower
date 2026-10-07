"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Building2 } from "lucide-react";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useAuth } from "@/context/AuthContext";

export default function PlatformHomePage() {
  const { t, locale } = useTranslation();
  const { user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (user?.userType === "client") {
      router.replace("/platform/customer-kpi/inbound");
    }
  }, [user, router]);

  if (!user) return null;

  const profileName =
    locale === "en" ? user.profile.displayNameEn : user.profile.displayNameEs;

  return (
    <div className="mx-auto max-w-5xl">
      <ModulePageHeader
        kicker={t("sidebar.home")}
        title={`${t("dashboard.welcome")}, ${user.email}`}
        subtitle={
          <>
            {t("dashboard.profile")}: <span className="font-medium text-ledger-ink">{profileName}</span>
          </>
        }
      />

      {user.userType === "client" && user.clientShortname && (
        <span className="mb-6 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-medium text-quick-yellow">
          <Building2 className="h-3.5 w-3.5" />
          {t("dashboard.company")}: {user.clientShortname}
        </span>
      )}

      <div className="glass-card p-8">
        <h2 className="font-display text-xl font-semibold text-white">
          {t("sidebar.customerKpi")}
        </h2>
        <p className="mt-2 text-sm text-quick-gray-light">
          {locale === "en"
            ? "Use the left sidebar to open Inbound or Outbound client KPI dashboards."
            : "Use el menú lateral para abrir los dashboards Inbound u Outbound por cliente."}
        </p>
      </div>
    </div>
  );
}
