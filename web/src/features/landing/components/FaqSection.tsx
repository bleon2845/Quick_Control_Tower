"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

const QUESTIONS = ["services", "where", "ports", "ftl", "account", "who"] as const;

export function FaqSection() {
  const { t } = useTranslation();

  return (
    <section id="preguntas" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <div className="mx-auto w-full max-w-[1280px]">
        <div data-dot-anchor data-word={t("landing.stage.words.faq")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full max-w-[720px]" />
        <h2 className="mt-3 text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.faq.title")}</h2>
        <div className="mt-8 grid grid-cols-1 gap-4 min-[861px]:grid-cols-2">
          {QUESTIONS.map((id) => (
            <article key={id} className="rounded-2xl border border-grafito-line bg-grafito-ink2 px-5 py-4">
              <h3 className="text-[17px] font-semibold leading-snug">{t(`landing.stage.faq.items.${id}.question`)}</h3>
              <p className="mt-2 text-[15px] leading-relaxed text-grafito-d2">{t(`landing.stage.faq.items.${id}.answer`)}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
