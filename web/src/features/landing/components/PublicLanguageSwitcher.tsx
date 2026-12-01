"use client";

import { useEffect, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { localizedPath } from "@/i18n/public-routes";
import type { Locale } from "@/i18n/translations";

const LOCALES = ["en", "es"] as const;

function useLocationSuffix() {
  const [suffix, setSuffix] = useState("");
  useEffect(() => {
    const sync = () => setSuffix(window.location.search + window.location.hash);
    sync();
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);
  return suffix;
}

export function PublicLanguageSwitcher({ touch = false }: { touch?: boolean }) {
  const { locale, setLocale, onPublicRoute, t } = useTranslation();
  const suffix = useLocationSuffix();
  const size = touch ? "h-11 min-w-11" : "h-7 min-w-[34px]";

  const choose = (event: React.MouseEvent<HTMLAnchorElement>, lang: Locale) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    setLocale(lang);
  };

  return (
    <div data-theme="grafito" className="flex gap-0.5 rounded-[10px] border border-grafito-line p-[3px]" role="group" aria-label={t("landing.chrome.language")}>
      {LOCALES.map((lang) => {
        const active = locale === lang;
        const className = `${size} rounded-[7px] px-2 text-[12.5px] font-semibold motion-reduce:transition-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${
          active ? "bg-grafito-ink3 text-grafito-d1" : "text-grafito-d3 hover:text-grafito-d1"
        }`;
        if (!onPublicRoute) {
          return (
            <button key={lang} type="button" onClick={() => setLocale(lang)} aria-pressed={active} className={className}>
              {lang.toUpperCase()}
            </button>
          );
        }
        return (
          <a
            key={lang}
            href={`${localizedPath(lang)}${suffix}`}
            hrefLang={lang}
            lang={lang}
            aria-current={active ? true : undefined}
            onClick={(event) => choose(event, lang)}
            className={`inline-flex items-center justify-center ${className}`}
          >
            {lang.toUpperCase()}
          </a>
        );
      })}
    </div>
  );
}
