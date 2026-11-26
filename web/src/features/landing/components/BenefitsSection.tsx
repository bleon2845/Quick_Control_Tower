"use client";

import { Clock, Layers, Scan, ShieldCheck, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { PENDING_FIGURES } from "@/features/landing/model/pending-figures";

const CARDS: Array<{ metric: string; note: string; title: string; body: string; icon: LucideIcon }> = [
  { metric: PENDING_FIGURES.faster, note: "landing.stage.benefits.cards.faster.note", title: "landing.stage.benefits.cards.faster.title", body: "landing.stage.benefits.cards.faster.body", icon: Clock },
  { metric: PENDING_FIGURES.scale, note: "landing.stage.benefits.cards.scale.note", title: "landing.stage.benefits.cards.scale.title", body: "landing.stage.benefits.cards.scale.body", icon: Layers },
  { metric: PENDING_FIGURES.security, note: "landing.stage.benefits.cards.security.note", title: "landing.stage.benefits.cards.security.title", body: "landing.stage.benefits.cards.security.body", icon: ShieldCheck },
  { metric: PENDING_FIGURES.vision, note: "landing.stage.benefits.cards.vision.note", title: "landing.stage.benefits.cards.vision.title", body: "landing.stage.benefits.cards.vision.body", icon: Scan },
];

export function BenefitsSection() {
  const { t } = useTranslation();

  return (
    <section id="benef" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.benefits")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-1.5 max-w-[18ch] text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.benefits.title")}</h2>
        <p className="mt-3 max-w-[62ch] text-[16.5px] text-grafito-d2">{t("landing.stage.benefits.lead")}</p>
        <div className="mt-10 grid grid-cols-1 gap-[18px] min-[561px]:grid-cols-2 min-[1101px]:grid-cols-4">
          {CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <article key={card.title} className="group relative overflow-hidden rounded-2xl border border-grafito-line bg-grafito-ink2 px-[22px] py-[26px] transition duration-300 hover:border-cabina-y/50">
                <span aria-hidden className="pointer-events-none absolute -right-[34px] -top-[34px] h-[120px] w-[120px] rounded-full bg-cabina-y/[0.07] transition duration-300 group-hover:scale-150 motion-reduce:transform-none" />
                <Icon className="absolute right-5 top-5 h-6 w-6 text-cabina-y/75" aria-hidden />
                <p className="relative text-[44px] font-semibold leading-none tracking-[-0.02em] text-cabina-y">{card.metric}</p>
                <p className="mt-2 text-[13px] text-grafito-d3">{t(card.note)}</p>
                <h3 className="mt-[18px] text-[17px] font-semibold">{t(card.title)}</h3>
                <p className="mt-1.5 text-[14.5px] leading-normal text-grafito-d2">{t(card.body)}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
