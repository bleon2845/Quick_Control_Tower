"use client";

import Image from "next/image";
import { ArrowRight, DollarSign, FileText, Layers, Ship, Sparkles, Truck, Users, Warehouse, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const STEPS: Array<{ icon: LucideIcon; id: string; decide?: boolean }> = [
  { icon: FileText, id: "read" },
  { icon: Layers, id: "organize" },
  { icon: Sparkles, id: "prepare" },
  { icon: Users, id: "decide", decide: true },
];

const AREAS: Array<{ icon: LucideIcon; id: string }> = [
  { icon: Truck, id: "quotes" },
  { icon: Ship, id: "documents" },
  { icon: DollarSign, id: "billing" },
  { icon: Warehouse, id: "receiving" },
];

export function AgentsSection() {
  const { t } = useTranslation();

  return (
    <section id="agentes" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <div className="mx-auto grid w-full min-w-0 max-w-[1280px] items-start gap-10 min-[1101px]:grid-cols-[0.9fr_1.1fr] min-[1101px]:items-center">
        <div className="min-w-0">
          <div data-dot-anchor data-word={t("landing.stage.words.agents")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
          <h2 className="mt-3 max-w-[18ch] text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.agents.title")}</h2>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.agents.lead")}</p>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.agents.detail")}</p>
          <a href="#equipo" className="mt-5 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <Image src="/images/landing/team/brayan.png" alt="" width={76} height={76} sizes="38px" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t("landing.stage.agents.owner.name")}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t("landing.stage.agents.owner.role")}</span>
            </span>
          </a>
        </div>
        <div className="min-w-0">
          <h3 className="text-[18px] font-semibold">{t("landing.stage.agents.how")}</h3>
          <ol className="mt-4 grid grid-cols-1 gap-3 min-[561px]:grid-cols-2 min-[1101px]:grid-cols-4 min-[1101px]:gap-5">
            {STEPS.map((step, index) => {
              const Icon = step.icon;
              return (
                <li key={step.id} className="relative">
                  {index > 0 ? <ArrowRight className="absolute left-[-10px] top-1/2 hidden h-4 w-4 -translate-x-1/2 -translate-y-1/2 text-cabina-y min-[1101px]:block" aria-hidden /> : null}
                  <div className={`h-full rounded-2xl border px-3 py-3 ${step.decide ? "border-cabina-y bg-cabina-y text-grafito-ink" : "border-grafito-line bg-grafito-ink2"}`}>
                    <Icon className="h-5 w-5" aria-hidden />
                    <b className="mt-2 block text-sm font-semibold">{t(`landing.stage.agents.steps.${step.id}.name`)}</b>
                    <span className={`mt-1 block text-[13px] leading-snug ${step.decide ? "text-grafito-ink" : "text-grafito-d2"}`}>{t(`landing.stage.agents.steps.${step.id}.text`)}</span>
                  </div>
                </li>
              );
            })}
          </ol>
          <h3 className="mt-8 text-[18px] font-semibold">{t("landing.stage.agents.where")}</h3>
          <ul className="mt-4 grid grid-cols-1 gap-3 min-[561px]:grid-cols-2">
            {AREAS.map((area) => {
              const Icon = area.icon;
              return (
                <li key={area.id} className="rounded-2xl border border-grafito-line bg-grafito-ink2 px-4 py-3">
                  <span className="flex items-start gap-3">
                    <Icon className="mt-0.5 h-5 w-5 shrink-0 text-cabina-y" aria-hidden />
                    <span>
                      <b className="block text-sm font-semibold">{t(`landing.stage.agents.areas.${area.id}.name`)}</b>
                      <span className="mt-1 block text-[13.5px] leading-snug text-grafito-d2">{t(`landing.stage.agents.areas.${area.id}.text`)}</span>
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}
