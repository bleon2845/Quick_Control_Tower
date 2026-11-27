"use client";

import { usePathname } from "next/navigation";
import { useTranslation } from "@/i18n/LanguageProvider";
import ModulePageHeader from "@/components/platform/ModulePageHeader";

export default function BrokerageModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  const pathname = usePathname();
  const migrated =
    pathname === "/platform/brokerage/dashboard" ||
    pathname.startsWith("/platform/brokerage/quotes") ||
    pathname.startsWith("/platform/brokerage/settings");

  if (migrated) return <>{children}</>;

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
