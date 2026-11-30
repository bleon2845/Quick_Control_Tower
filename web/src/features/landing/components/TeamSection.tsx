"use client";

import Image from "next/image";
import { useTranslation } from "@/i18n/LanguageProvider";

const PEOPLE = ["claudia", "brayan", "yesnery", "ximena", "mauricio", "alfonso", "santiago"] as const;

export function TeamSection() {
  const { t } = useTranslation();

  return (
    <section id="equipo" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.team")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-3 text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.team.title")}</h2>
        <ul className="mt-8 grid grid-cols-2 gap-4 min-[561px]:grid-cols-4 min-[1101px]:grid-cols-7">
          {PEOPLE.map((id) => (
            <li key={id} className="text-center">
              <Image src={`/images/landing/team/${id}.png`} alt="" width={168} height={168} sizes="84px" className="mx-auto h-[84px] w-[84px] rounded-full object-cover" />
              <h3 className="mt-3 text-[15px] font-semibold leading-tight">{t(`landing.stage.team.people.${id}.name`)}</h3>
              <p className="mt-1 text-[12.5px] font-medium leading-snug text-cabina-y">{t(`landing.stage.team.people.${id}.role`)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
