"use client";

import { Clock, Globe, Lock, Scale } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const benefitKeys = ["speed", "scale", "security", "vision"] as const;
const icons = { speed: Clock, scale: Scale, security: Lock, vision: Globe };

export default function Benefits() {
  const { t } = useTranslation();

  return (
    <section id="beneficios" className="relative bg-quick-black py-24 sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
            {t("benefits.section")}
          </span>
          <h2 className="section-heading mt-3">
            {t("benefits.title")}{" "}
            <span className="text-gradient">{t("benefits.titleHighlight")}</span>
          </h2>
        </div>

        <div className="mt-16 grid gap-8 lg:grid-cols-2">
          {benefitKeys.map((key) => {
            const Icon = icons[key];
            return (
              <div
                key={key}
                className="group relative overflow-hidden rounded-2xl border border-white/5 bg-gradient-to-br from-quick-gray-dark to-quick-black p-8 transition-all duration-300 hover:border-quick-yellow/20"
              >
                <div className="absolute -right-8 -top-8 h-32 w-32 rounded-full bg-quick-yellow/5 transition-transform group-hover:scale-150" />

                <div className="relative flex gap-6">
                  <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-quick-yellow/10">
                    <Icon className="h-6 w-6 text-quick-yellow" />
                  </div>

                  <div className="flex-1">
                    <h3 className="font-display text-xl font-semibold text-white">
                      {t(`benefits.items.${key}.title`)}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-quick-gray-light">
                      {t(`benefits.items.${key}.description`)}
                    </p>

                    <div className="mt-4 flex items-baseline gap-2">
                      <span className="font-display text-3xl font-bold text-quick-yellow">
                        {t(`benefits.items.${key}.metric`)}
                      </span>
                      <span className="text-xs text-quick-gray-light">
                        {t(`benefits.items.${key}.metricLabel`)}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
