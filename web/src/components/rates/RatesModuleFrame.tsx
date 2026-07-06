"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

export default function RatesModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <div className="mb-8 border-b border-quick-yellow/20 pb-6">
        <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
          {t("sidebar.rates")}
        </div>
        <h1 className="font-display text-3xl font-bold text-white">{t("rates.title")}</h1>
        <p className="mt-2 max-w-3xl text-quick-gray-light">{t("rates.subtitle")}</p>
      </div>
      {children}
    </div>
  );
}
