"use client";

import { Globe } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function LanguageSwitcher() {
  const { locale, setLocale } = useTranslation();

  return (
    <div className="flex items-center rounded-lg border border-white/10 bg-quick-black/50 p-0.5">
      <Globe className="ml-2 h-4 w-4 text-quick-yellow" aria-hidden />
      {(["es", "en"] as const).map((lang) => (
        <button
          key={lang}
          type="button"
          onClick={() => setLocale(lang)}
          className={`rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
            locale === lang
              ? "bg-quick-yellow text-quick-black"
              : "text-quick-gray-light hover:text-white"
          }`}
          aria-label={lang === "es" ? "Español" : "English"}
          aria-pressed={locale === lang}
        >
          {lang.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
