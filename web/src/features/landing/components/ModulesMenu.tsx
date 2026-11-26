"use client";

import { DollarSign, Gauge, Sparkles, Truck, Users, Warehouse } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  PUBLIC_MENU,
  PUBLIC_MENU_GROUPS,
  PUBLIC_QUICK_LINKS,
  type PublicMenuIcon,
} from "@/features/landing/model/modules-menu";

const ICONS: Record<PublicMenuIcon, LucideIcon> = {
  truck: Truck,
  warehouse: Warehouse,
  gauge: Gauge,
  dollar: DollarSign,
  users: Users,
  spark: Sparkles,
};

const GROUP_LABEL: Record<(typeof PUBLIC_MENU_GROUPS)[number], string> = {
  operate: "landing.chrome.groups.operate",
  analyze: "landing.chrome.groups.analyze",
  engage: "landing.chrome.groups.engage",
};

type ModulesMenuProps = {
  open: boolean;
  caretLeft: number;
  onNavigate: () => void;
};

export function ModulesMenu({ open, caretLeft, onNavigate }: ModulesMenuProps) {
  const { t } = useTranslation();

  return (
    <div
      id="public-modules-menu"
      role="dialog"
      aria-label={t("landing.chrome.menuTitle")}
      aria-hidden={!open}
      inert={!open}
      className={`fixed left-1/2 top-[88px] z-[49] grid w-[min(1040px,calc(100%-32px))] origin-top -translate-x-1/2 grid-cols-1 overflow-hidden rounded-2xl border border-menu-border bg-menu-bg text-cabina-t1 shadow-menu motion-reduce:transition-none max-[860px]:top-[84px] max-[860px]:max-h-[calc(100vh-100px)] max-[860px]:overflow-auto min-[861px]:grid-cols-[1fr_300px] ${
        open ? "visible translate-y-0 scale-100 opacity-100" : "pointer-events-none invisible -translate-y-2 scale-[0.985] opacity-0"
      } transition duration-200`}
    >
      <span
        aria-hidden
        className="absolute top-[-7px] hidden h-3.5 w-3.5 rotate-45 border-l border-t border-menu-border bg-menu-bg min-[861px]:block"
        style={{ left: caretLeft }}
      />
      <div className="px-6 pt-[22px]">
        <div className="flex items-baseline justify-between border-b border-menu-line pb-4">
          <h2 className="text-base font-semibold">{t("landing.chrome.menuTitle")}</h2>
          <p className="text-[13.5px] text-cabina-t3">{t("landing.chrome.menuSubtitle")}</p>
        </div>
        <div className="grid grid-cols-1 gap-x-2 py-3.5 min-[861px]:grid-cols-3">
          {PUBLIC_MENU_GROUPS.map((group) => (
            <div key={group}>
              <h3 className="px-2.5 pb-2 pt-1.5 text-[12.5px] font-medium text-cabina-t3">{t(GROUP_LABEL[group])}</h3>
              {PUBLIC_MENU.filter((item) => item.group === group).map((item) => {
                const Icon = ICONS[item.icon];
                return (
                  <a
                    key={item.id}
                    href={item.href}
                    onClick={onNavigate}
                    className="group flex items-start gap-3 rounded-[10px] p-2.5 hover:bg-menu-hover focus-visible:bg-menu-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
                  >
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-[9px] border border-menu-border bg-menu-bg group-hover:border-cabina-y group-hover:bg-cabina-y group-focus-visible:border-cabina-y group-focus-visible:bg-cabina-y">
                      <Icon className="h-[18px] w-[18px]" aria-hidden />
                    </span>
                    <span>
                      <b className="block text-[14.5px] font-semibold">{t(item.nameKey)}</b>
                      <span className="block text-[13px] leading-snug text-cabina-t3">{t(item.summaryKey)}</span>
                    </span>
                  </a>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <aside className="border-t border-menu-line bg-menu-side p-5 min-[861px]:border-l min-[861px]:border-t-0">
        <div className="rounded-xl border border-menu-agent-border bg-menu-agent p-3.5">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <span className="grid h-[26px] w-[26px] place-items-center rounded-[7px] bg-cabina-y">
              <Sparkles className="h-3.5 w-3.5" aria-hidden />
            </span>
            <span>{t("landing.chrome.agentName")}</span>
            <em className="ml-auto text-[12.5px] font-semibold not-italic text-cabina-y-ink">{t("landing.chrome.agentStatus")}</em>
          </div>
          <p className="mt-2.5 text-[13.5px] text-cabina-t2">{t("landing.chrome.agentSummary")}</p>
        </div>
        <div className="mt-[18px]">
          <h3 className="mb-1.5 text-[12.5px] font-medium text-cabina-t3">{t("landing.chrome.quickLinks")}</h3>
          {PUBLIC_QUICK_LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              onClick={onNavigate}
              className="flex items-center justify-between gap-2 border-b border-menu-line py-2 text-[13.5px] last:border-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
            >
              <span>{t(link.labelKey)}</span>
              <span className="text-[12.5px] text-cabina-t3">{t(link.contextKey)}</span>
            </a>
          ))}
        </div>
      </aside>
      <div className="col-span-full flex items-center justify-between border-t border-menu-line px-6 py-3 text-[13px] text-cabina-t3">
        <span>
          {t("landing.chrome.shortcutBefore")}
          <kbd className="mx-0.5 inline-grid h-5 min-w-5 place-items-center rounded-[5px] border border-cabina-b2 bg-menu-bg px-1 text-[11.5px] text-cabina-t2">G</kbd>
          <kbd className="mx-0.5 inline-grid h-5 min-w-5 place-items-center rounded-[5px] border border-cabina-b2 bg-menu-bg px-1 text-[11.5px] text-cabina-t2">M</kbd>
          {t("landing.chrome.shortcutAfter")}
        </span>
        <a href="#modulos" onClick={onNavigate} className="hover:text-cabina-t1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y">
          {t("landing.chrome.tour")}
        </a>
      </div>
    </div>
  );
}
