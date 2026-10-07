"use client";

import {
  BarChart3,
  Bell,
  FileSpreadsheet,
  Layers,
  RefreshCw,
  Users,
} from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

/** Landing "Capabilities" section (the module cards live in landing/ModulesShowcase). */
export default function Features() {
  const { t } = useTranslation();

  const features = [
    { icon: Layers, key: "consolidation" },
    { icon: BarChart3, key: "dashboards" },
    { icon: RefreshCw, key: "sync" },
    { icon: FileSpreadsheet, key: "reports" },
    { icon: Bell, key: "alerts" },
    { icon: Users, key: "access" },
  ];

  return (
    <section id="capacidades" className="scroll-mt-20 pt-16 sm:pt-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-mid">
          {t("landing.capabilities.section")}
        </p>
        <h2 className="mt-1.5 font-serif text-3xl font-normal tracking-tight text-ledger-ink sm:text-4xl">
          {t("features.highlight")}
        </h2>
        <p className="mt-2 max-w-3xl text-[15px] leading-relaxed text-ledger-ink-2">
          {t("landing.capabilities.subtitle")}
        </p>

        <div className="mt-7 grid gap-[18px] sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature) => (
            <div
              key={feature.key}
              className="group rounded-xl border border-ledger-rule bg-ledger-surface p-[22px] transition duration-300 hover:-translate-y-1 hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402,0_14px_34px_rgba(253,212,2,0.2)]"
            >
              <div className="mb-3.5 inline-grid h-10 w-10 place-items-center rounded-[10px] bg-ledger-mid-bg text-ledger-mid transition-colors duration-300 group-hover:bg-quick-yellow group-hover:text-ledger-ink">
                <feature.icon className="h-5 w-5" />
              </div>
              <h3 className="text-[15.5px] font-semibold text-ledger-ink">
                {t(`features.items.${feature.key}.title`)}
              </h3>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ledger-ink-2">
                {t(`features.items.${feature.key}.description`)}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
