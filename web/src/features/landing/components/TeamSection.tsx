"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

const PEOPLE = ["claudia", "brayan", "yesnery", "ximena", "mauricio", "alfonso", "santiago"] as const;

export function TeamSection() {
  const { t } = useTranslation();

  return (
    <section id="equipo" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.team")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-1.5 text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.team.title")}</h2>
        <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.team.lead")}</p>
        <div className="mx-auto mt-9 flex max-w-[1280px] flex-wrap justify-center gap-4">
          {PEOPLE.map((id) => (
            <article key={id} className="flex w-[290px] items-center gap-4 rounded-2xl border border-grafito-line bg-grafito-ink2/75 py-4 pl-4 pr-[18px] max-[560px]:w-full">
              <span className="grid h-[84px] w-[84px] shrink-0 place-items-center rounded-full border-[1.5px] border-grafito-line2 p-[3px] transition-colors hover:border-cabina-y">
                <img src={`/images/landing/team/${id}.png`} alt="" className="h-full w-full rounded-full object-cover" />
              </span>
              <span>
                <h3 className="text-base font-semibold leading-tight">{t(`landing.stage.team.people.${id}.name`)}</h3>
                <p className="mt-0.5 text-[13.5px] font-medium leading-snug text-cabina-y">{t(`landing.stage.team.people.${id}.role`)}</p>
              </span>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
