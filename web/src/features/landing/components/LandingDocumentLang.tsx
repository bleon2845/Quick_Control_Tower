"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

export function LandingDocumentLang({ children }: { children: React.ReactNode }) {
  const { locale } = useTranslation();
  return (
    <div lang={locale} data-theme="grafito" className="qct-public relative min-h-screen overflow-x-hidden bg-grafito-ink font-plex text-grafito-d1">
      {children}
    </div>
  );
}
