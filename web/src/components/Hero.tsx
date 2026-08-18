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

export default function Hero() {
  const { t } = useTranslation();

  const stats = [
    { icon: Database, label: t("hero.stats.multiSource"), value: t("hero.stats.multiSourceValue") },
    { icon: BarChart3, label: t("hero.stats.dashboards"), value: t("hero.stats.dashboardsValue") },
    { icon: Shield, label: t("hero.stats.security"), value: t("hero.stats.securityValue") },
    { icon: TrendingUp, label: t("hero.stats.analysis"), value: t("hero.stats.analysisValue") },
  ];

  return (
    <section
      id="inicio"
      className="relative overflow-hidden border-b border-white/5 bg-quick-gray-dark/50 pt-16"
    >
      <div className="absolute inset-0 bg-grid-pattern bg-[size:64px_64px] opacity-50" />

      <div className="relative z-10 mx-auto flex w-full max-w-7xl flex-col items-center px-4 py-12 text-center sm:px-6 sm:py-16 lg:px-8">
        <h1 className="font-display text-4xl font-bold leading-tight tracking-tight sm:text-5xl md:text-6xl lg:text-7xl animate-slide-up">
          <span className="text-white">{t("hero.titleQuick")}</span>
          <span className="text-gradient">{t("hero.titleControl")}</span>
        </h1>

        <div className="mt-4 inline-flex items-center gap-2 rounded-full border border-quick-yellow/30 bg-quick-yellow/10 px-4 py-2 text-sm font-medium text-quick-yellow animate-fade-in">
          <Zap className="h-4 w-4" />
          {t("hero.badge")}
        </div>

        <p
          className="mt-6 max-w-3xl text-lg text-quick-gray-light sm:text-xl animate-slide-up"
          style={{ animationDelay: "0.1s" }}
        >
          {t("hero.description")}
        </p>

        <div
          className="mt-8 flex flex-col gap-4 sm:flex-row animate-slide-up"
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
          className="mt-12 grid w-full max-w-4xl grid-cols-2 gap-4 sm:grid-cols-4 animate-fade-in"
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
    </section>
  );
}
