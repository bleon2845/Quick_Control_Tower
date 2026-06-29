"use client";

import {
  ArrowRight,
  BarChart3,
  Database,
  Shield,
  TrendingUp,
  Zap,
} from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import PlatformCoverBanner from "@/components/platform/PlatformCoverBanner";

export default function Hero() {
  const { t } = useTranslation();

  const stats = [
    { icon: Database, label: t("hero.stats.multiSource"), value: t("hero.stats.multiSourceValue") },
    { icon: BarChart3, label: t("hero.stats.dashboards"), value: t("hero.stats.dashboardsValue") },
    { icon: Shield, label: t("hero.stats.security"), value: t("hero.stats.securityValue") },
    { icon: TrendingUp, label: t("hero.stats.analysis"), value: t("hero.stats.analysisValue") },
  ];

  return (
    <section id="inicio" className="relative min-h-screen overflow-hidden pt-16">
      <PlatformCoverBanner variant="hero" />

      <div className="absolute left-1/4 top-1/3 h-72 w-72 animate-pulse-glow rounded-full bg-quick-yellow/5 blur-3xl" />
      <div className="absolute bottom-1/4 right-1/4 h-96 w-96 animate-pulse-glow rounded-full bg-quick-yellow/5 blur-3xl" />

      <div className="relative z-10 mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl flex-col items-center justify-center px-4 py-20 text-center sm:px-6 lg:px-8">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-4 py-2 text-sm font-medium text-quick-yellow animate-fade-in backdrop-blur-sm">
          <Zap className="h-4 w-4" />
          {t("hero.badge")}
        </div>

        <h1 className="font-display text-4xl font-bold leading-tight tracking-tight sm:text-5xl md:text-6xl lg:text-7xl animate-slide-up">
          <span className="text-white">{t("hero.titleQuick")}</span>
          <span className="text-gradient">{t("hero.titleControl")}</span>
        </h1>

        <p
          className="mt-6 max-w-3xl text-lg text-quick-gray-light sm:text-xl animate-slide-up"
          style={{ animationDelay: "0.1s" }}
        >
          {t("hero.description")}
        </p>

        <div
          className="mt-10 flex flex-col gap-4 sm:flex-row animate-slide-up"
          style={{ animationDelay: "0.2s" }}
        >
          <a href="#plataforma" className="btn-primary text-base">
            {t("hero.explorePlatform")}
            <ArrowRight className="h-5 w-5" />
          </a>
          <a href="#integraciones" className="btn-secondary text-base">
            {t("hero.viewIntegrations")}
          </a>
        </div>

        <div
          className="mt-20 grid w-full max-w-4xl grid-cols-2 gap-4 sm:grid-cols-4 animate-fade-in"
          style={{ animationDelay: "0.4s" }}
        >
          {stats.map((stat) => (
            <div
              key={stat.label}
              className="glass-card p-4 text-center transition-transform hover:scale-105 sm:p-6"
            >
              <stat.icon className="mx-auto mb-2 h-6 w-6 text-quick-yellow" />
              <div className="font-display text-xl font-bold text-quick-yellow sm:text-2xl">
                {stat.value}
              </div>
              <div className="text-xs text-quick-gray-light sm:text-sm">{stat.label}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="absolute bottom-8 left-1/2 z-10 -translate-x-1/2">
        <div className="flex h-10 w-6 items-start justify-center rounded-full border-2 border-quick-yellow/40 p-1">
          <div className="h-2 w-1 animate-bounce rounded-full bg-quick-yellow" />
        </div>
      </div>
    </section>
  );
}
