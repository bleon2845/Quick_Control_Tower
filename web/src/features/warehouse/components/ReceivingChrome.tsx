"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";

const LINKS = [
  { href: "/platform/warehouse/receiving", labelKey: "receiving.nav.list", exact: true },
  { href: "/platform/warehouse/receiving/dashboard", labelKey: "receiving.nav.dashboard", exact: false },
  { href: "/platform/warehouse/receiving/receipts", labelKey: "receiving.nav.receipts", exact: false },
] as const;

type ReceivingChromeProps = {
  title: string;
  subtitle: string;
  dataAsOfLabel?: string;
  dataAsOf?: string;
  actions?: ReactNode;
  children: ReactNode;
};

export function ReceivingChrome({ title, subtitle, dataAsOfLabel, dataAsOf, actions, children }: ReceivingChromeProps) {
  const { t } = useTranslation();
  const pathname = usePathname();

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader title={title} subtitle={subtitle} dataAsOfLabel={dataAsOfLabel} dataAsOf={dataAsOf} actions={actions} />
      <nav aria-label={t("receiving.nav.label")} className="mb-4 flex gap-[22px] border-b border-cabina-b1">
        {LINKS.map((link) => {
          const active = link.exact ? pathname === link.href : pathname.startsWith(link.href);
          return (
            <Link
              key={link.href}
              href={link.href}
              aria-current={active ? "page" : undefined}
              className={`inline-flex h-[38px] items-center border-b-2 text-[13px] font-medium ${cabinaFocus} ${
                active ? "border-cabina-y text-cabina-t1" : "border-transparent text-cabina-t2"
              }`}
            >
              {t(link.labelKey)}
            </Link>
          );
        })}
      </nav>
      {children}
    </div>
  );
}
