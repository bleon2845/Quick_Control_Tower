"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { localizedPath } from "@/i18n/public-routes";
import type { Locale } from "@/i18n/translations";
import { useAnalyticsNotice } from "@/features/landing/analytics/AnalyticsProvider";
import { activeLanguage, trackOutbound, trackServiceSelect } from "@/features/landing/analytics/events";
import { selectService, type ServiceChoice } from "@/features/landing/model/select-service";

const SERVICES: Array<{ id: ServiceChoice | "warehouse"; href: string; labelKey: string }> = [
  { id: "local", href: "#red", labelKey: "landing.stage.transport.services.local.name" },
  { id: "ftl", href: "#red", labelKey: "landing.stage.transport.services.ftl.name" },
  { id: "ltl", href: "#red", labelKey: "landing.stage.transport.services.ltl.name" },
  { id: "dray", href: "#red", labelKey: "landing.stage.transport.services.dray.name" },
  { id: "cross", href: "#red", labelKey: "landing.stage.transport.services.cross.name" },
  { id: "warehouse", href: "#m-wh", labelKey: "landing.chrome.footer.warehousing" },
];

const TOWER = [
  { href: "#ecosistema", labelKey: "landing.chrome.footer.how" },
  { href: "#plataforma", labelKey: "landing.chrome.nav.platform" },
  { href: "#agentes", labelKey: "landing.chrome.nav.agents" },
  { href: "#integ", labelKey: "landing.chrome.footer.integrations" },
  { href: "#preguntas", labelKey: "landing.chrome.nav.faq" },
] as const;

export function PublicFooter() {
  const { t, locale, setLocale, onPublicRoute } = useTranslation();
  const { configured, openNotice } = useAnalyticsNotice();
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
  const choose = (event: React.MouseEvent<HTMLAnchorElement>, lang: Locale) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    setLocale(lang);
  };
  const quick = locale === "es"
    ? [
        { href: "https://quick.us/es/sobre-nosotros/", labelKey: "landing.chrome.footer.about", destination: "about" as const },
        { href: "https://quick.us/es/contactanos/", labelKey: "landing.chrome.footer.contact", destination: "contact" as const },
        { href: "https://quick.us/es/transportistas/", labelKey: "landing.chrome.footer.carriers", destination: "carriers" as const },
        { href: "https://quick.us/es/terminos-y-condiciones/", labelKey: "landing.chrome.footer.terms", destination: "terms" as const },
      ]
    : [
        { href: "https://quick.us/about-us/", labelKey: "landing.chrome.footer.about", destination: "about" as const },
        { href: "https://quick.us/contact-us/", labelKey: "landing.chrome.footer.contact", destination: "contact" as const },
        { href: "https://quick.us/carriers/", labelKey: "landing.chrome.footer.carriers", destination: "carriers" as const },
        { href: "https://quick.us/terms-and-conditions/", labelKey: "landing.chrome.footer.terms", destination: "terms" as const },
      ];

  return (
    <footer id="contacto" className="border-t border-grafito-line bg-grafito-ink px-6 py-10 text-sm text-grafito-d2">
      <div className="mx-auto grid max-w-[1280px] grid-cols-1 gap-8 min-[561px]:grid-cols-2 min-[1101px]:grid-cols-4">
        <div>
          <Image src="/images/landing/logo-claro.png" alt="Quick.us" width={1090} height={275} sizes="120px" className="h-[22px] w-auto" />
          <p className="mt-3 max-w-[32ch] text-[14px] leading-relaxed">{t("landing.chrome.footer.blurb")}</p>
          <p className="mt-3 text-[14px] leading-relaxed">
            8404 NW 90th St, Suite 100
            <br />
            Medley, Florida
            <br />
            <a href="mailto:contact@quick.us" className="underline-offset-2 hover:text-grafito-d1 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[1023px]:inline-flex max-[1023px]:min-h-11 max-[1023px]:items-center">contact@quick.us</a>
          </p>
        </div>
        <nav aria-label={t("landing.chrome.footer.services")}>
          <h2 className="text-[13px] font-semibold text-grafito-d1">{t("landing.chrome.footer.services")}</h2>
          <ul className="mt-2">
            {SERVICES.map((item) => (
              <li key={item.id}>
                <a
                  href={item.href}
                  onClick={() => {
                    trackServiceSelect(item.id, "footer", activeLanguage());
                    if (item.id !== "warehouse") selectService(item.id);
                  }}
                  className="inline-flex min-h-8 items-center max-[1023px]:min-h-11 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
                >
                  {t(item.labelKey)}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <nav aria-label={t("landing.chrome.footer.tower")}>
          <h2 className="text-[13px] font-semibold text-grafito-d1">{t("landing.chrome.footer.tower")}</h2>
          <ul className="mt-2">
            {TOWER.map((item) => (
              <li key={item.href}>
                <a href={item.href} className="inline-flex min-h-8 items-center max-[1023px]:min-h-11 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
                  {t(item.labelKey)}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <nav aria-label="Quick">
          <h2 className="text-[13px] font-semibold text-grafito-d1">Quick</h2>
          <ul className="mt-2">
            {quick.map((item) => (
              <li key={item.href}>
                <a href={item.href} onClick={() => trackOutbound(item.destination, activeLanguage())} className="inline-flex min-h-8 items-center max-[1023px]:min-h-11 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
                  {t(item.labelKey)}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="mx-auto mt-8 flex max-w-[1280px] flex-wrap items-center justify-between gap-4 border-t border-grafito-line pt-4 min-[561px]:pr-44">
        <span>{t("landing.chrome.copyright")}</span>
        <div className="flex flex-wrap items-center gap-2">
          {configured ? (
            <button type="button" id="qct-analytics-choices" onClick={openNotice} className="inline-flex h-11 items-center rounded-[10px] px-3 text-sm font-semibold text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
              {t("landing.analytics.choices")}
            </button>
          ) : null}
          {(["en", "es"] as const).map((lang) => {
            const className = `inline-flex h-11 items-center rounded-[10px] px-3 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${locale === lang ? "text-grafito-d1" : "text-grafito-d3"}`;
            const label = t(lang === "en" ? "landing.chrome.footer.english" : "landing.chrome.footer.spanish");
            if (!onPublicRoute) {
              return (
                <button key={lang} type="button" aria-pressed={locale === lang} onClick={() => setLocale(lang)} className={className}>
                  {label}
                </button>
              );
            }
            return (
              <a key={lang} href={`${localizedPath(lang)}${suffix}`} hrefLang={lang} lang={lang} aria-current={locale === lang ? true : undefined} onClick={(event) => choose(event, lang)} className={className}>
                {label}
              </a>
            );
          })}
        </div>
      </div>
    </footer>
  );
}
