"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

const LOCALES = ["en", "es"] as const;

export function PublicLanguageSwitcher({ touch = false }: { touch?: boolean }) {
  const { locale, setLocale, t } = useTranslation();

  return (
    <div className="flex gap-0.5 rounded-[10px] border border-grafito-line p-[3px]" role="group" aria-label={t("landing.chrome.language")}>
      {LOCALES.map((lang) => (
        <button
          key={lang}
          type="button"
          onClick={() => setLocale(lang)}
          aria-pressed={locale === lang}
          className={`${touch ? "h-11 min-w-11" : "h-7 min-w-[34px]"} rounded-[7px] px-2 text-[12.5px] font-semibold motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${
            locale === lang
              ? "bg-grafito-ink3 text-grafito-d1"
              : "text-grafito-d3 hover:text-grafito-d1"
          }`}
        >
          {lang.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
