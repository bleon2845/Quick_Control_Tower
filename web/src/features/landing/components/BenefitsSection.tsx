"use client";

import { Check, Gauge, Route, Users, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const CARDS: Array<{ id: string; icon: LucideIcon }> = [
  { id: "handoffs", icon: Users },
  { id: "grow", icon: Route },
  { id: "measure", icon: Gauge },
  { id: "people", icon: Check },
];

export function BenefitsSection() {
  const { t } = useTranslation();

  return (
    <section id="benef" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.benefits")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-3 max-w-[18ch] text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em] min-[1101px]:max-w-none min-[1101px]:text-wrap">{t("landing.stage.benefits.title")}</h2>
        <p className="mt-3 max-w-[760px] text-[16.5px] text-grafito-d2">{t("landing.stage.benefits.lead")}</p>
        <div className="mt-8 grid grid-cols-1 gap-[18px] min-[561px]:grid-cols-2 min-[1101px]:grid-cols-4">
          {CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <article key={card.id} className="rounded-2xl border border-grafito-line bg-grafito-ink2 px-[22px] py-[26px]">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-[28px] font-semibold leading-none tracking-[-0.02em] text-cabina-y">{t(`landing.stage.benefits.cards.${card.id}.metric`)}</p>
                    <p className="mt-2 text-[13px] text-grafito-d2">{t(`landing.stage.benefits.cards.${card.id}.note`)}</p>
                  </div>
                  <Icon className="h-6 w-6 shrink-0 text-cabina-y" aria-hidden />
                </div>
                <h3 className="mt-[18px] text-[17px] font-semibold">{t(`landing.stage.benefits.cards.${card.id}.title`)}</h3>
                <p className="mt-1.5 text-[14.5px] leading-normal text-grafito-d2">{t(`landing.stage.benefits.cards.${card.id}.body`)}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
