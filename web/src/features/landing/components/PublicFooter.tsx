"use client";

import { useTranslation } from "@/i18n/LanguageProvider";

const LINKS = [
  { href: "#plataforma", labelKey: "landing.chrome.nav.platform" },
  { href: "#red", labelKey: "landing.chrome.nav.transportation" },
  { href: "#equipo", labelKey: "landing.chrome.nav.team" },
] as const;

export function PublicFooter() {
  const { t } = useTranslation();

  return (
    <footer className="border-t border-grafito-line bg-grafito-ink px-6 py-8 text-sm text-grafito-d2">
      <div className="mx-auto flex max-w-[1376px] flex-wrap items-center justify-between gap-6">
        <img src="/images/landing/logo-claro.png" alt="Quick.us" className="h-[22px] w-auto" />
        <nav className="flex gap-[22px]" aria-label={t("landing.chrome.footerNav")}>
          {LINKS.map((link) => (
            <a key={link.href} href={link.href} className="hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
              {t(link.labelKey)}
            </a>
          ))}
        </nav>
        <span className="inline-flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-cabina-pos" aria-hidden />
          {t("landing.chrome.systemsOk")}
        </span>
        <span>{t("landing.chrome.copyright")}</span>
      </div>
    </footer>
  );
}
