"use client";

import { ArrowRightLeft, CheckCircle2 } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const integrationKeys = ["mintsoft", "primus", "quickbooks", "bigin", "api", "more"] as const;
const initials = ["MS", "PR", "QB", "BG", "API", "+"];

export default function Integrations() {
  const { t } = useTranslation();

  return (
    <section
      id="integraciones"
      className="relative border-y border-white/5 bg-quick-gray-dark/50 py-24 sm:py-32"
    >
      <div className="absolute inset-0 bg-grid-pattern bg-[size:64px_64px] opacity-50" />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col items-center text-center lg:flex-row lg:items-end lg:justify-between lg:text-left">
          <div className="max-w-2xl">
            <span className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
              {t("integrations.section")}
            </span>
            <h2 className="section-heading mt-3">
              {t("integrations.title")}{" "}
              <span className="text-gradient">{t("integrations.titleHighlight")}</span>
            </h2>
            <p className="mt-4 text-lg text-quick-gray-light">{t("integrations.subtitle")}</p>
          </div>

          <div className="mt-8 flex items-center gap-3 rounded-full border border-quick-yellow/20 bg-quick-yellow/5 px-5 py-3 lg:mt-0">
            <ArrowRightLeft className="h-5 w-5 text-quick-yellow" />
            <span className="text-sm font-medium text-quick-yellow">
              {t("integrations.bidirectional")}
            </span>
          </div>
        </div>

        <div className="mt-16 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {integrationKeys.map((key, index) => (
            <div
              key={key}
              className="group flex items-start gap-4 rounded-2xl border border-white/5 bg-quick-black/60 p-6 transition-all duration-300 hover:border-quick-yellow/30 hover:bg-quick-black"
            >
              <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-quick-yellow font-display text-sm font-bold text-quick-black transition-transform group-hover:scale-110">
                {initials[index]}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-display text-lg font-semibold text-white">
                    {t(`integrations.items.${key}.name`)}
                  </h3>
                  <CheckCircle2 className="h-4 w-4 text-quick-yellow opacity-0 transition-opacity group-hover:opacity-100" />
                </div>
                <span className="text-xs font-medium uppercase tracking-wider text-quick-yellow">
                  {t(`integrations.items.${key}.category`)}
                </span>
                <p className="mt-1 text-sm text-quick-gray-light">
                  {t(`integrations.items.${key}.description`)}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
