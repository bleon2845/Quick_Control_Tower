"use client";

import { DollarSign, Gauge, Sparkles, Truck, Users, Warehouse, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { PUBLIC_MENU, type PublicMenuIcon } from "@/features/landing/model/modules-menu";

const ICONS: Record<PublicMenuIcon, LucideIcon> = {
  truck: Truck,
  warehouse: Warehouse,
  gauge: Gauge,
  dollar: DollarSign,
  users: Users,
  spark: Sparkles,
};

export function ModulesGrid() {
  const { t } = useTranslation();

  return (
    <section id="modulos" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.modules")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-1.5 max-w-[20em] text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.modules.title")}</h2>
        <p className="mt-3 max-w-[62ch] text-[16.5px] text-grafito-d2">{t("landing.stage.modules.lead")}</p>
        <div className="mt-10 grid grid-cols-1 gap-[30px] min-[561px]:grid-cols-2 min-[1101px]:grid-cols-3">
          {PUBLIC_MENU.map((item) => {
            const Icon = ICONS[item.icon];
            return (
              <a
                key={item.id}
                href={item.href}
                className="group flex flex-col gap-2 rounded-[14px] border border-grafito-line bg-grafito-ink2/60 p-[18px] transition hover:border-cabina-y hover:bg-grafito-ink2/90 motion-reduce:transition-none"
              >
                <span className="grid h-[38px] w-[38px] place-items-center rounded-[10px] bg-grafito-ink3 text-cabina-y">
                  <Icon className="h-[19px] w-[19px]" aria-hidden />
                </span>
                <b className="mt-1 text-base font-semibold group-hover:text-cabina-y">{t(item.nameKey)}</b>
                <span className="text-sm leading-snug text-grafito-d2">{t(item.summaryKey)}</span>
              </a>
            );
          })}
        </div>
      </div>
    </section>
  );
}
