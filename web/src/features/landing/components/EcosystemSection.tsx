"use client";

import Image from "next/image";
import { ArrowDown, ArrowRight, ChevronDown, Flag, MapPin, Ship, Truck, Warehouse, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const STEPS: Array<{ icon: LucideIcon; nameKey: string; textKey: string }> = [
  { icon: Flag, nameKey: "landing.stage.ecosystem.steps.origin.name", textKey: "landing.stage.ecosystem.steps.origin.text" },
  { icon: Ship, nameKey: "landing.stage.ecosystem.steps.drayage.name", textKey: "landing.stage.ecosystem.steps.drayage.text" },
  { icon: Warehouse, nameKey: "landing.stage.ecosystem.steps.warehouse.name", textKey: "landing.stage.ecosystem.steps.warehouse.text" },
  { icon: Truck, nameKey: "landing.stage.ecosystem.steps.transportation.name", textKey: "landing.stage.ecosystem.steps.transportation.text" },
  { icon: MapPin, nameKey: "landing.stage.ecosystem.steps.destination.name", textKey: "landing.stage.ecosystem.steps.destination.text" },
];

const TOPICS = ["operations", "service", "agents", "finance"] as const;

function StepCard({ icon: Icon, name, text }: { icon: LucideIcon; name: string; text: string }) {
  return (
    <div className="flex h-full w-full flex-1 flex-col rounded-2xl border border-grafito-line bg-grafito-ink2 px-4 py-4">
      <span className="grid h-9 w-9 place-items-center rounded-lg bg-cabina-y text-grafito-ink">
        <Icon className="h-4 w-4" aria-hidden />
      </span>
      <b className="mt-3 block text-[15px] font-semibold">{name}</b>
      <span className="mt-1 block text-[13px] leading-snug text-grafito-d2">{text}</span>
    </div>
  );
}

export function EcosystemSection() {
  const { t } = useTranslation();

  return (
    <section id="ecosistema" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.ecosystem")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-3 max-w-[22ch] text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em] min-[1101px]:max-w-none min-[1101px]:text-wrap">{t("landing.stage.ecosystem.title")}</h2>
        <p className="mt-3 max-w-[68ch] text-[16.5px] text-grafito-d2">{t("landing.stage.ecosystem.lead")}</p>

        <div className="relative mt-8 hidden min-[1101px]:block">
          <div className="relative">
            <p className="absolute left-1/2 top-4 z-[1] -translate-x-1/2 -translate-y-1/2 bg-grafito-ink px-3 text-[14px] text-grafito-d1">{t("landing.stage.ecosystem.direct")}</p>
            <div aria-hidden className="pointer-events-none absolute left-[calc((100%-136px)/10)] right-[calc((100%-136px)/10)] top-0 h-10">
              <span className="absolute left-4 right-4 top-4 h-px bg-[repeating-linear-gradient(to_right,#FDD402_0_5px,transparent_5px_9px)]" />
              <span className="absolute left-0 top-4 h-4 w-4 rounded-tl-2xl border-l border-t border-dashed border-[#FDD402]" />
              <span className="absolute right-0 top-4 h-4 w-4 rounded-tr-2xl border-r border-t border-dashed border-[#FDD402]" />
              <span className="absolute bottom-0 left-0 top-8 w-px bg-[repeating-linear-gradient(to_bottom,#FDD402_0_5px,transparent_5px_9px)]" />
              <span className="absolute bottom-0 right-0 top-8 w-px bg-[repeating-linear-gradient(to_bottom,#FDD402_0_5px,transparent_5px_9px)]" />
              <ArrowDown className="absolute bottom-0 right-0 h-4 w-4 translate-x-1/2 translate-y-[3px] text-cabina-y" />
            </div>
            <ol className="grid grid-cols-5 items-stretch gap-[34px] pt-10">
              {STEPS.map((step, index) => (
                <li key={step.nameKey} className="relative flex min-w-0 flex-col">
                  {index < STEPS.length - 1 ? <ArrowRight className="absolute left-[calc(100%+17px)] top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 text-cabina-y" aria-hidden /> : null}
                  <StepCard icon={step.icon} name={t(step.nameKey)} text={t(step.textKey)} />
                  <span aria-hidden className="absolute left-1/2 top-full h-[34px] w-px -translate-x-1/2 bg-[repeating-linear-gradient(to_bottom,#FDD402_0_5px,transparent_5px_9px)]" />
                </li>
              ))}
            </ol>
          </div>
          <div className="relative mt-[34px] overflow-hidden rounded-2xl border border-cabina-y bg-grafito-ink2 px-5 py-4">
            <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(120%_80%_at_50%_0%,rgba(253,212,2,0.14),transparent_70%)]" />
            <div className="relative flex items-center gap-6">
              <span className="flex shrink-0 items-center gap-2">
                <Image src="/images/landing/logo-claro.png" alt="" width={1090} height={275} sizes="96px" className="h-6 w-auto" />
                <span className="text-[13px] text-grafito-d2">{t("landing.stage.integrations.core")}</span>
              </span>
              {TOPICS.map((topic) => (
                <span key={topic} className="min-w-0 flex-1">
                  <b className="block text-sm font-semibold">{t(`landing.stage.ecosystem.topics.${topic}.name`)}</b>
                  <span className="mt-0.5 block text-[13px] leading-snug text-grafito-d2">{t(`landing.stage.ecosystem.topics.${topic}.text`)}</span>
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-8 min-[1101px]:hidden">
          <ol className="flex flex-col items-stretch gap-2">
            {STEPS.map((step, index) => (
              <li key={step.nameKey}>
                {index > 0 ? <ChevronDown className="mx-auto my-1 h-4 w-4 text-cabina-y" aria-hidden /> : null}
                <StepCard icon={step.icon} name={t(step.nameKey)} text={t(step.textKey)} />
              </li>
            ))}
          </ol>
          <p className="mt-4 rounded-xl border border-dashed border-cabina-y px-4 py-3 text-[14px] text-grafito-d1">{t("landing.stage.ecosystem.direct")}</p>
          <div className="mt-4 flex items-center gap-2">
            <Image src="/images/landing/logo-claro.png" alt="" width={1090} height={275} sizes="96px" className="h-6 w-auto" />
            <span className="text-[13px] text-grafito-d2">{t("landing.stage.integrations.core")}</span>
          </div>
          <ul className="mt-3 grid grid-cols-1 gap-3 min-[561px]:grid-cols-2">
            {TOPICS.map((topic) => (
              <li key={topic} className="relative overflow-hidden rounded-xl border border-grafito-line bg-grafito-ink2 px-4 py-3">
                <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(120%_80%_at_50%_0%,rgba(253,212,2,0.14),transparent_70%)]" />
                <span className="relative block">
                  <b className="block text-sm font-semibold">{t(`landing.stage.ecosystem.topics.${topic}.name`)}</b>
                  <span className="mt-0.5 block text-[13px] leading-snug text-grafito-d2">{t(`landing.stage.ecosystem.topics.${topic}.text`)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
