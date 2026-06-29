"use client";

import Image from "next/image";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function FinanceModuleFrame({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();

  return (
    <div className="w-full">
      <div className="mb-6 border-b border-quick-yellow/20 pb-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative h-14 w-44 shrink-0 sm:h-16 sm:w-52">
            <Image
              src="/images/quick-logo.png"
              alt="Quick"
              fill
              className="object-contain object-left"
              priority
            />
          </div>
          <div className="min-w-0 text-right sm:text-right">
            <div className="mb-1 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-quick-yellow">
              {t("sidebar.finances")}
            </div>
            <h1 className="font-display text-2xl font-bold text-white sm:text-3xl">{t("finance.title")}</h1>
          </div>
        </div>
        <p className="mt-3 max-w-3xl text-sm text-quick-gray-light">{t("finance.subtitle")}</p>
      </div>
      {children}
    </div>
  );
}
