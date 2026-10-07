"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { UiThemeProvider } from "@/context/UiThemeContext";

export default function FinanceModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();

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
          <h1 className="font-serif text-[30px] font-normal leading-tight text-ledger-ink">
            {t("finance.title")}
          </h1>
          <p className="mt-2 max-w-3xl text-[13px] text-ledger-ink-2">{t("finance.subtitle")}</p>
        </div>
        {children}
      </div>
    </UiThemeProvider>
  );
}
