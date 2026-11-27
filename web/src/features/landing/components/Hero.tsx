"use client";

import { OPEN_LOGIN_EVENT } from "@/features/landing/model/open-login";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useLandingMotion } from "@/features/landing/hooks/useDotScenes";

export function Hero() {
  const { t } = useTranslation();
  const { heroReady } = useLandingMotion();

  return (
    <section id="inicio" data-page-section data-landing-scene="hero" className="relative flex min-h-[100svh] flex-col justify-start overflow-hidden px-6 pt-[100px]">
      <div className="pointer-events-none absolute left-1/2 top-[30%] h-[560px] w-[min(1000px,92vw)] -translate-x-1/2 -translate-y-1/2 bg-[radial-gradient(closest-side,rgba(253,212,2,0.14),transparent)]" aria-hidden />
      <div className="min-h-[40vh] flex-1" />
      <div className={`relative mx-auto max-w-4xl text-center motion-reduce:translate-y-0 motion-reduce:opacity-100 ${heroReady ? "translate-y-0 opacity-100" : "translate-y-2.5 opacity-0"} transition duration-700`}>
        <h1 className="mx-auto max-w-[16ch] text-[clamp(34px,4.6vw,60px)] font-semibold leading-[1.06] tracking-[-0.025em]">
          {t("landing.stage.hero.title")}
        </h1>
        <p className="mx-auto mt-[18px] max-w-[56ch] text-[clamp(16px,1.4vw,19px)] text-grafito-d2">{t("landing.stage.hero.lead")}</p>
        <div className="mt-[30px] flex flex-wrap justify-center gap-3">
          <button
            type="button"
            onClick={() => window.dispatchEvent(new Event(OPEN_LOGIN_EVENT))}
            className="inline-flex h-11 items-center rounded-[10px] bg-cabina-y px-5 text-[15px] font-semibold text-grafito-ink hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            {t("landing.chrome.signIn")}
          </button>
          <a
            href="#plataforma"
            className="inline-flex h-11 items-center rounded-[10px] border border-grafito-line2 px-5 text-[15px] font-semibold text-grafito-d1 hover:bg-grafito-ink3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            {t("landing.stage.hero.see")}
          </a>
        </div>
      </div>
      <div className="mt-auto flex flex-col items-center gap-1.5 pb-8 pt-10 text-[12.5px] text-grafito-d3">
        <i aria-hidden className="h-7 w-px bg-gradient-to-b from-cabina-y to-transparent motion-safe:animate-pulse" />
        <span>{t("landing.stage.hero.cue")}</span>
      </div>
    </section>
  );
}
