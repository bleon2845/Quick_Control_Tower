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
    <section id="plataforma" className="relative bg-quick-black py-24 sm:py-32">
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col items-center text-center lg:flex-row lg:items-end lg:justify-between lg:text-left">
          <div className="max-w-2xl">
            <span className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
              {t("features.section")}
            </span>
            <h2 className="section-heading mt-3">
              {t("features.title")}{" "}
              <span className="text-gradient">{t("features.titleHighlight")}</span>
            </h2>
            <p className="mt-4 text-lg text-quick-gray-light">{t("features.subtitle")}</p>
          </div>

          <div className="mt-8 flex items-center gap-3 rounded-full border border-quick-yellow/20 bg-quick-yellow/5 px-5 py-3 lg:mt-0">
            <Layers className="h-5 w-5 text-quick-yellow" />
            <span className="text-sm font-medium text-quick-yellow">
              {t("features.highlight")}
            </span>
          </div>
        </div>

        <div className="mt-16 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature, index) => (
            <div
              key={feature.key}
              className="group glass-card p-8 transition-all duration-300 hover:border-quick-yellow/30 hover:shadow-lg hover:shadow-quick-yellow/5"
              style={{ animationDelay: `${index * 0.1}s` }}
            >
              <div className="mb-5 inline-flex rounded-xl bg-quick-yellow/10 p-3 transition-colors group-hover:bg-quick-yellow/20">
                <feature.icon className="h-6 w-6 text-quick-yellow" />
              </div>
              <h3 className="font-display text-xl font-semibold text-white">
                {t(`features.items.${feature.key}.title`)}
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-quick-gray-light">
                {t(`features.items.${feature.key}.description`)}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
