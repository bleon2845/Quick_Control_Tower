"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import PublicQuotePage from "@/components/quotes/PublicQuotePage";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";
import { PageHeader } from "@/shared/ui/page-header";

export default function TransportQuoteRegisterPage() {
  const { t } = useTranslation();
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && user?.userType === "client") router.replace("/platform");
  }, [isLoading, router, user]);

  if (!isLoading && user?.userType === "client") return null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader title={t("brokerage.freightQuotes.registerTitle")} subtitle={t("brokerage.freightQuotes.registerSubtitle")} />
      <PublicQuotePage variant="platform" />
    </div>
  );
}
