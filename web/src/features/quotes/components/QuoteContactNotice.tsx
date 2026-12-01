"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

const CONTACT_URL = {
  en: "https://quick.us/contact-us/",
  es: "https://quick.us/es/contactanos/",
} as const;

/** Replaces the quote form for visitors until the customer form is ready. */
export function QuoteContactNotice({ embedded = false }: { embedded?: boolean }) {
  const { t, locale } = useTranslation();
  const Title = embedded ? "h2" : "h1";

  return (
    <div
      data-theme="grafito"
      className={
        embedded
          ? "relative px-6 py-16 font-plex text-grafito-d1 min-[961px]:px-8"
          : "qct-public relative min-h-screen overflow-hidden bg-grafito-ink px-6 py-28 font-plex text-grafito-d1 min-[961px]:px-8"
      }
    >
      <div className="relative mx-auto w-full max-w-[640px]">
        {embedded ? (
          <div data-dot-anchor data-word={t("landing.chrome.quoteWord")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
        ) : null}
        <div className="relative z-[1] rounded-[18px] border border-grafito-line bg-grafito-ink2 p-6">
          <Title id="quote-title" className="text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">
            {t("landing.chrome.quoteTitle")}
          </Title>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.chrome.quoteContactBody")}</p>
          <a
            href={CONTACT_URL[locale]}
            className="mt-6 inline-flex h-11 items-center rounded-[10px] bg-cabina-y px-5 text-[15px] font-semibold text-grafito-ink hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            {t("landing.chrome.quoteContactCta")}
          </a>
        </div>
      </div>
    </div>
  );
}
