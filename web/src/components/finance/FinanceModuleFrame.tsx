"use client";

import { usePathname } from "next/navigation";
import { useTranslation } from "@/i18n/LanguageProvider";
import { UiThemeProvider } from "@/context/UiThemeContext";

export default function FinanceModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  const pathname = usePathname();
  const isDashboard = pathname === "/platform/finances/dashboard";
  const isBilling = pathname?.startsWith("/platform/finances/billing") ?? false;
  if (isDashboard || isBilling) return <>{children}</>;

  const isCustomers = pathname?.startsWith("/platform/finances/settings/customers") ?? false;
  const isStatusAutomations = pathname?.startsWith("/platform/finances/settings/status-automations") ?? false;
  const title = isBilling
    ? t("finance.billingTitle")
    : isCustomers
      ? t("finance.customerCatalog.title")
      : isStatusAutomations
        ? t("sidebar.statusAutomations")
        : t("finance.title");
  const subtitle = isBilling
    ? t("finance.billingSubtitle")
    : isCustomers
      ? t("finance.customerCatalog.subtitle")
      : isStatusAutomations
        ? t("importDocuments.subtitle")
        : t("finance.subtitle");

  return (
    <UiThemeProvider theme="ledger">
      <div
        data-theme="ledger"
        className="-m-3 min-h-full bg-ledger-paper p-3 text-ledger-ink sm:-m-5 sm:p-5 lg:-m-6 lg:p-6"
      >
        <div className="mb-8 border-b border-ledger-rule pb-6">
          <p className="mb-2 text-[11px] font-medium uppercase tracking-[0.18em] text-ledger-ink-3">
            {t("sidebar.finances")}
          </p>
          <h1 className="font-serif text-[30px] font-normal leading-tight text-ledger-ink">{title}</h1>
          <p className="mt-2 max-w-3xl text-[13px] text-ledger-ink-2">{subtitle}</p>
        </div>
        {children}
      </div>
    </UiThemeProvider>
  );
}
