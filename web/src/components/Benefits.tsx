"use client";

import { Clock, Globe, Lock, Scale } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const benefitKeys = ["speed", "scale", "security", "vision"] as const;
const icons = { speed: Clock, scale: Scale, security: Lock, vision: Globe };

export default function Benefits() {
  const { t } = useTranslation();

  return (
    <section id="beneficios" className="scroll-mt-20 pt-16 sm:pt-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-mid">
          {t("benefits.section")}
        </p>
        <h2 className="mt-1.5 font-serif text-3xl font-normal tracking-tight text-ledger-ink sm:text-4xl">
          {t("benefits.title")} {t("benefits.titleHighlight")}
        </h2>
        <p className="mt-2 max-w-3xl text-[15px] leading-relaxed text-ledger-ink-2">
          {t("landing.benefits.subtitle")}
        </p>

        <div className="mt-7 grid gap-[18px] sm:grid-cols-2 lg:grid-cols-4">
          {benefitKeys.map((key) => {
            const Icon = icons[key];
            return (
              <div
                key={key}
                className="group relative overflow-hidden rounded-xl border border-[#2a2a2a] bg-[#141414] p-6 text-white transition duration-300 hover:border-quick-yellow/50"
              >
                <div
                  className="absolute -right-8 -top-8 h-28 w-28 rounded-full bg-quick-yellow/[0.07] transition-transform duration-300 group-hover:scale-150"
                  aria-hidden
                />
                <Icon className="absolute right-5 top-5 h-5 w-5 text-quick-yellow/70" aria-hidden />

                <div className="relative">
                  <div className="text-[40px] font-semibold leading-none tracking-tight text-quick-yellow">
                    {t(`benefits.items.${key}.metric`)}
                  </div>
                  <div className="mt-2 text-xs text-[#8D887D]">{t(`benefits.items.${key}.metricLabel`)}</div>
                  <h3 className="mt-4 text-[15.5px] font-semibold text-white">
                    {t(`benefits.items.${key}.title`)}
                  </h3>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-[#B9B5AC]">
                    {t(`benefits.items.${key}.description`)}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
