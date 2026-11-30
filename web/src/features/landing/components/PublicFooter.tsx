"use client";

import Image from "next/image";
import { useTranslation } from "@/i18n/LanguageProvider";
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
  const { t, locale, setLocale } = useTranslation();
  const quick = locale === "es"
    ? [
        { href: "https://quick.us/es/sobre-nosotros/", labelKey: "landing.chrome.footer.about" },
        { href: "https://quick.us/es/contactanos/", labelKey: "landing.chrome.footer.contact" },
        { href: "https://quick.us/es/transportistas/", labelKey: "landing.chrome.footer.carriers" },
        { href: "https://quick.us/es/terminos-y-condiciones/", labelKey: "landing.chrome.footer.terms" },
      ]
    : [
        { href: "https://quick.us/about-us/", labelKey: "landing.chrome.footer.about" },
        { href: "https://quick.us/contact-us/", labelKey: "landing.chrome.footer.contact" },
        { href: "https://quick.us/carriers/", labelKey: "landing.chrome.footer.carriers" },
        { href: "https://quick.us/terms-and-conditions/", labelKey: "landing.chrome.footer.terms" },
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
            <a href="mailto:contact@quick.us" className="underline-offset-2 hover:text-grafito-d1 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y max-[560px]:inline-flex max-[560px]:min-h-11 max-[560px]:items-center">contact@quick.us</a>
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
                <a href={item.href} className="inline-flex min-h-8 items-center max-[1023px]:min-h-11 hover:text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
                  {t(item.labelKey)}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="mx-auto mt-8 flex max-w-[1280px] flex-wrap items-center justify-between gap-4 border-t border-grafito-line pt-4 min-[561px]:pr-44">
        <span>{t("landing.chrome.copyright")}</span>
        <div className="flex gap-2">
          <button type="button" aria-pressed={locale === "en"} onClick={() => setLocale("en")} className={`inline-flex h-11 items-center rounded-[10px] px-3 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${locale === "en" ? "text-grafito-d1" : "text-grafito-d3"}`}>
            {t("landing.chrome.footer.english")}
          </button>
          <button type="button" aria-pressed={locale === "es"} onClick={() => setLocale("es")} className={`inline-flex h-11 items-center rounded-[10px] px-3 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${locale === "es" ? "text-grafito-d1" : "text-grafito-d3"}`}>
            {t("landing.chrome.footer.spanish")}
          </button>
        </div>
      </div>
    </footer>
  );
}
