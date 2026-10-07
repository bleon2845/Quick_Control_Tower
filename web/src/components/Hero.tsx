"use client";

import { ArrowRight, BarChart3, Database, Shield, TrendingUp } from "lucide-react";
import PlatformPreview from "@/components/landing/PlatformPreview";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function Hero() {
  const { t } = useTranslation();

  const stats = [
    { icon: Database, label: t("hero.stats.multiSource"), value: t("hero.stats.multiSourceValue") },
    { icon: BarChart3, label: t("hero.stats.dashboards"), value: t("hero.stats.dashboardsValue") },
    { icon: Shield, label: t("hero.stats.security"), value: t("hero.stats.securityValue") },
    { icon: TrendingUp, label: t("hero.stats.analysis"), value: t("hero.stats.analysisValue") },
  ];

  return (
    <>
      <section id="inicio" className="relative overflow-hidden bg-[#141414] pt-16 text-white">
        <div className="absolute inset-0 bg-grid-pattern bg-[size:56px_56px]" aria-hidden />

        <div className="relative z-10 mx-auto flex w-full max-w-7xl flex-col items-center px-4 pb-44 pt-12 text-center sm:px-6 sm:pb-56 sm:pt-16 lg:px-8 lg:pb-72">
          <div className="inline-flex animate-fade-in items-center gap-2 rounded-full border border-quick-yellow/35 bg-quick-yellow/10 px-3.5 py-1.5 text-xs font-semibold tracking-wide text-quick-yellow">
            <span className="h-1.5 w-1.5 rounded-full bg-quick-yellow" aria-hidden />
            {t("hero.badge")}
          </div>

          <h1 className="mt-5 animate-slide-up font-serif text-5xl font-normal leading-[1.02] tracking-tight sm:text-6xl lg:text-7xl">
            <span className="text-white">{t("hero.titleQuick")}</span>
            <span className="text-quick-yellow">{t("hero.titleControl")}</span>
          </h1>

          <p
            className="mt-5 max-w-2xl animate-slide-up text-base leading-relaxed text-[#B9B5AC] sm:text-lg"
            style={{ animationDelay: "0.1s" }}
          >
            {t("hero.description")}
          </p>

          <div
            className="mt-7 flex animate-slide-up flex-col gap-3 sm:flex-row"
            style={{ animationDelay: "0.2s" }}
          >
            <a
              href="#plataforma"
              className="inline-flex items-center justify-center gap-2 rounded-md bg-quick-yellow px-5 py-3 text-sm font-semibold text-[#141414] transition hover:bg-quick-yellow-light active:scale-[0.98]"
            >
              {t("hero.explorePlatform")}
              <ArrowRight className="h-4 w-4" />
            </a>
            <a
              href="#integraciones"
              className="inline-flex items-center justify-center gap-2 rounded-md border border-quick-yellow/40 px-5 py-3 text-sm font-semibold text-quick-yellow transition hover:border-quick-yellow hover:bg-quick-yellow/10 active:scale-[0.98]"
            >
              {t("hero.viewIntegrations")}
            </a>
          </div>

          <div
            className="mt-10 grid w-full max-w-4xl animate-fade-in grid-cols-2 gap-3.5 sm:grid-cols-4"
            style={{ animationDelay: "0.4s" }}
          >
            {stats.map((stat) => (
              <div
                key={stat.label}
                className="rounded-[10px] border border-white/10 bg-[#1d1d1d]/80 px-3 py-4 text-center transition duration-200 hover:scale-105 hover:border-quick-yellow/40 hover:bg-[#222]"
              >
                <stat.icon className="mx-auto h-5 w-5 text-quick-yellow" />
                <div className="mt-1.5 text-lg font-semibold text-white sm:text-xl">{stat.value}</div>
                <div className="text-xs text-[#8D887D]">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <div className="relative z-10 mx-auto -mt-36 max-w-6xl px-4 sm:-mt-48 sm:px-6 lg:-mt-64 lg:px-8">
        <PlatformPreview label={t("landing.preview.label")} />
      </div>
    </>
  );
}
