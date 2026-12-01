"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

export function SkipLink() {
  const { t } = useTranslation();

  return (
    <a
      href="#contenido"
      className="sr-only z-[60] rounded-md bg-cabina-y px-3 py-2 text-sm font-semibold text-grafito-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:outline focus:outline-2 focus:outline-offset-2 focus:outline-cabina-y"
    >
      {t("landing.chrome.skip")}
    </a>
  );
}
