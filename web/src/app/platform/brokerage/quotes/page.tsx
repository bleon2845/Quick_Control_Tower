"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import PublicQuotePage from "@/components/quotes/PublicQuotePage";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function TransportQuoteRegisterPage() {
  const { t } = useTranslation();
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && user?.userType === "client") router.replace("/platform");
  }, [isLoading, router, user]);

  if (!isLoading && user?.userType === "client") return null;

  return (
    <div className="w-full">
      <ModulePageHeader
        kicker={t("sidebar.brokerage")}
        title={t("brokerage.freightQuotes.registerTitle")}
        subtitle={t("brokerage.freightQuotes.registerSubtitle")}
      />
      <PublicQuotePage variant="platform" />
    </div>
  );
}
