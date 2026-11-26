"use client";

import { BarChart3, Check, Gauge, Layers } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ViewShowcase, type ShowcaseView } from "@/features/landing/components/ViewShowcase";
import { PENDING_FIGURES } from "@/features/landing/model/pending-figures";

const ICONS = [Layers, BarChart3, Check, Gauge] as const;

export function PlatformSection() {
  const { t } = useTranslation();
  const views: ShowcaseView[] = [
    { title: t("landing.stage.platform.views.center.title"), text: t("landing.stage.platform.views.center.text"), image: "/images/landing/centro.jpg", url: "home" },
    { title: t("landing.stage.platform.views.menu.title"), text: t("landing.stage.platform.views.menu.text"), image: "/images/landing/menu.jpg", url: "transportation" },
    { title: t("landing.stage.platform.views.transport.title"), text: t("landing.stage.platform.views.transport.text"), image: "/images/landing/transporte.jpg", url: "transportation/quotes" },
    { title: t("landing.stage.platform.views.warehouse.title"), text: t("landing.stage.platform.views.warehouse.text"), image: "/images/landing/almacen.jpg", url: "warehouse/inventory" },
    { title: t("landing.stage.platform.views.finance.title"), text: t("landing.stage.platform.views.finance.text"), image: "/images/landing/finanzas.jpg", url: "finance" },
  ];
  const stats = [
    { value: PENDING_FIGURES.sources, label: t("landing.stage.platform.stats.sources.label") },
    { value: t("landing.stage.platform.stats.dashboards.value"), label: t("landing.stage.platform.stats.dashboards.label") },
    { value: t("landing.stage.platform.stats.security.value"), label: t("landing.stage.platform.stats.security.label") },
    { value: t("landing.stage.platform.stats.analysis.value"), label: t("landing.stage.platform.stats.analysis.label") },
  ];

  return (
    <section id="plataforma" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <ViewShowcase
        views={views}
        exampleLabel={t("landing.stage.example")}
        intro={
          <>
            <div data-dot-anchor data-word={t("landing.stage.words.platform")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
            <h2 className="mt-1.5 text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.platform.title")}</h2>
            <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.platform.lead")}</p>
          </>
        }
        after={
          <a href="#equipo" className="mt-4 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <img src="/images/landing/team/brayan.png" alt="" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t("landing.stage.platform.leadName")}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t("landing.stage.platform.leadRole")}</span>
            </span>
          </a>
        }
      />
      <div className="mx-auto mt-6 grid w-full max-w-[1280px] grid-cols-2 gap-3 min-[1101px]:grid-cols-4">
        {stats.map((stat, index) => {
          const Icon = ICONS[index];
          return (
            <div key={stat.label} className="flex items-center gap-3 rounded-[14px] border border-grafito-line bg-grafito-ink2/70 px-4 py-3.5">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-[10px] bg-grafito-ink3 text-cabina-y">
                <Icon className="h-[18px] w-[18px]" aria-hidden />
              </span>
              <span>
                <b className="block text-xl font-semibold leading-none tracking-[-0.01em]">{stat.value}</b>
                <span className="mt-1 block text-[13px] text-grafito-d2">{stat.label}</span>
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
