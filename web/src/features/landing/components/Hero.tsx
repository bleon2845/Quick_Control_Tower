"use client";

import { Layers, MapPin, Route, Ship, Truck, Warehouse } from "lucide-react";
import { MotionToggle } from "@/features/landing/components/MotionToggle";
import { activeLanguage, trackServiceSelect } from "@/features/landing/analytics/events";
import { selectService, type ServiceChoice } from "@/features/landing/model/select-service";
import { useTranslation } from "@/i18n/LanguageProvider";

const SERVICES: Array<{ id: ServiceChoice | "warehouse"; href: string; labelKey: string; icon: typeof MapPin }> = [
  { id: "local", href: "#red", labelKey: "landing.stage.transport.services.local.name", icon: MapPin },
  { id: "ftl", href: "#red", labelKey: "landing.stage.transport.services.ftl.name", icon: Truck },
  { id: "ltl", href: "#red", labelKey: "landing.stage.transport.services.ltl.name", icon: Layers },
  { id: "dray", href: "#red", labelKey: "landing.stage.transport.services.dray.name", icon: Ship },
  { id: "cross", href: "#red", labelKey: "landing.stage.transport.services.cross.name", icon: Route },
  { id: "warehouse", href: "#m-wh", labelKey: "landing.chrome.footer.warehousing", icon: Warehouse },
];

export function Hero() {
  const { t } = useTranslation();

  return (
    <section id="inicio" data-landing-scene="hero" className="relative flex min-h-[100svh] flex-col justify-start overflow-hidden px-6 pt-[calc(30svh+min(13svh,7.82vw,145px)+28px)]">
      <MotionToggle className="absolute right-6 top-[calc(30svh+min(13svh,7.82vw,145px)-4px)] z-[2] -translate-y-full min-[1241px]:right-[176px]" />
      <div className="pointer-events-none absolute left-1/2 top-[28%] h-[560px] w-[min(1000px,92vw)] -translate-x-1/2 -translate-y-1/2 bg-[radial-gradient(closest-side,rgba(253,212,2,0.14),transparent)]" aria-hidden />
      <div className="relative mx-auto mb-8 max-w-4xl text-center">
        <h1 className="mx-auto max-w-[18ch] text-balance text-[clamp(34px,4.6vw,60px)] font-semibold leading-[1.06] tracking-[-0.025em]">
          {t("landing.stage.hero.title")}
        </h1>
        <p className="mx-auto mt-[18px] max-w-[56ch] text-[clamp(16px,1.4vw,19px)] text-grafito-d2">{t("landing.stage.hero.lead")}</p>
        <div className="mt-[30px] flex w-full flex-col gap-3 min-[561px]:w-auto min-[561px]:flex-row min-[561px]:flex-wrap min-[561px]:justify-center">
          <a
            href="#red"
            className="inline-flex h-11 w-full items-center justify-center rounded-[10px] bg-white px-5 text-[15px] font-semibold text-grafito-ink hover:bg-white/90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[561px]:w-auto"
          >
            {t("landing.stage.hero.services")}
          </a>
          <a
            href="#plataforma"
            className="inline-flex h-11 w-full items-center justify-center rounded-[10px] border border-grafito-line2 px-5 text-[15px] font-semibold text-grafito-d1 hover:bg-grafito-ink3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y min-[561px]:w-auto"
          >
            {t("landing.stage.hero.see")}
          </a>
        </div>
      </div>
      <nav className="mx-auto mt-auto grid w-full max-w-[1280px] grid-cols-2 gap-2 border-t border-grafito-line py-6 min-[561px]:grid-cols-3 min-[861px]:grid-cols-6" aria-label={t("landing.chrome.exploreServices")}>
        {SERVICES.map((item) => {
          const Icon = item.icon;
          return (
            <a
              key={item.id}
              href={item.href}
              onClick={() => {
                trackServiceSelect(item.id, "hero", activeLanguage());
                if (item.id !== "warehouse") selectService(item.id);
              }}
              className="inline-flex min-h-11 items-center justify-center gap-2 text-sm font-medium text-grafito-d1 hover:text-cabina-y focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
            >
              <Icon className="h-4 w-4 text-cabina-y" aria-hidden />
              {t(item.labelKey)}
            </a>
          );
        })}
      </nav>
    </section>
  );
}
