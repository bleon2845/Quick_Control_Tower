"use client";

import { DollarSign, Gauge, Sparkles, Truck, Users, Warehouse, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { ViewShowcase, type ShowcaseView } from "@/features/landing/components/ViewShowcase";

const LINKS: Array<{ href: string; icon: LucideIcon; nameKey: string; textKey: string }> = [
  { href: "#red", icon: Truck, nameKey: "landing.stage.platform.links.transportation.name", textKey: "landing.stage.platform.links.transportation.text" },
  { href: "#m-wh", icon: Warehouse, nameKey: "landing.stage.platform.links.warehouse.name", textKey: "landing.stage.platform.links.warehouse.text" },
  { href: "#m-kpi", icon: Gauge, nameKey: "landing.stage.platform.links.kpis.name", textKey: "landing.stage.platform.links.kpis.text" },
  { href: "#m-fin", icon: DollarSign, nameKey: "landing.stage.platform.links.finance.name", textKey: "landing.stage.platform.links.finance.text" },
  { href: "#m-com", icon: Users, nameKey: "landing.stage.platform.links.commercial.name", textKey: "landing.stage.platform.links.commercial.text" },
  { href: "#agentes", icon: Sparkles, nameKey: "landing.stage.platform.links.agents.name", textKey: "landing.stage.platform.links.agents.text" },
];

export function PlatformSection() {
  const { t } = useTranslation();
  const views: ShowcaseView[] = [
    { title: t("landing.stage.platform.views.center.title"), text: t("landing.stage.platform.views.center.text"), image: "/images/landing/views/plat_center.jpg", url: "platform" },
    { title: t("landing.stage.platform.views.transport.title"), text: t("landing.stage.platform.views.transport.text"), image: "/images/landing/views/plat_transport.jpg", url: "brokerage" },
    { title: t("landing.stage.platform.views.warehouse.title"), text: t("landing.stage.platform.views.warehouse.text"), image: "/images/landing/views/wh_inbound_asn.jpg", url: "warehouse/receiving" },
    { title: t("landing.stage.platform.views.kpis.title"), text: t("landing.stage.platform.views.kpis.text"), image: "/images/landing/views/kpi_in.jpg", url: "customer-kpi/inbound" },
    { title: t("landing.stage.platform.views.finance.title"), text: t("landing.stage.platform.views.finance.text"), image: "/images/landing/views/fin_dashboard.jpg", url: "finances/dashboard" },
  ];

  return (
    <section id="plataforma" data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 pb-16 pt-24 min-[961px]:px-8 min-[1101px]:justify-center min-[1101px]:pb-12 min-[1101px]:pt-[88px]">
      <ViewShowcase
        group="platform"
        listLabel={t("landing.stage.platform.title")}
        views={views}
        tight
        exampleLabel={t("landing.stage.example")}
        intro={
          <>
            <div data-dot-anchor data-word={t("landing.stage.words.platform")} aria-hidden className="h-[clamp(72px,8vw,96px)] w-full" />
            <h2 className="mt-2.5 text-balance text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.platform.title")}</h2>
            <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.platform.lead")}</p>
          </>
        }
      />
      <div id="modulos" className="mx-auto mt-2 grid w-full max-w-[1280px] scroll-mt-24 grid-cols-2 gap-3 min-[561px]:grid-cols-3 min-[1101px]:grid-cols-6">
        {LINKS.map((link) => {
          const Icon = link.icon;
          return (
            <a key={link.href} href={link.href} className="rounded-[14px] border border-grafito-line bg-grafito-ink2 px-3 py-3 hover:border-grafito-line2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
              <span className="grid h-8 w-8 place-items-center rounded-[9px] bg-grafito-ink3 text-cabina-y">
                <Icon className="h-4 w-4" aria-hidden />
              </span>
              <b className="mt-2 block text-[13.5px] font-semibold leading-tight">{t(link.nameKey)}</b>
              <span className="mt-1 block text-[12.5px] leading-snug text-grafito-d2">{t(link.textKey)}</span>
            </a>
          );
        })}
      </div>
    </section>
  );
}
