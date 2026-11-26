"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Box, Download } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

const shell = "-m-3 min-h-full bg-cabina-bg p-4 text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6";

export function ReceivingFrame({
  title,
  subtitle,
  dataAsOf,
  onExport,
  children,
}: {
  title: string;
  subtitle: string;
  dataAsOf?: string;
  onExport?: () => void;
  children: React.ReactNode;
}) {
  const { t } = useTranslation();
  const pathname = usePathname();
  const dashboard = "/platform/warehouse/receiving/dashboard";
  const receipts = "/platform/warehouse/receiving/receipts";

  return (
    <div className={shell}>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <span className="flex h-[30px] w-[30px] items-center justify-center rounded-lg bg-cabina-y text-cabina-on-y">
          <Box className="h-4 w-4" strokeWidth={1.9} aria-hidden />
        </span>
        <span className="text-[14px] font-semibold">Warehouse</span>
        <span className="h-[22px] w-px bg-cabina-b2" aria-hidden />
        <nav className="flex rounded-[11px] border border-cabina-b1 bg-cabina-s1 p-[3px] shadow-card" aria-label="Receiving">
          <FrameLink href={dashboard} active={pathname.startsWith(dashboard)} label={t("receiving.nav.dashboard")} />
          <FrameLink href={receipts} active={pathname.startsWith(receipts)} label={t("receiving.nav.receipts")} />
        </nav>
        {dataAsOf ? (
          <p className="ml-auto flex items-center gap-2 text-[12.5px] text-cabina-t2">
            <span className="h-1.5 w-1.5 rounded-full bg-cabina-pos" aria-hidden />
            {dataAsOf}
          </p>
        ) : null}
      </div>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-cabina-t1">{title}</h1>
          <p className="mt-1 text-[13px] text-cabina-t2">{subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex rounded-[9px] border border-cabina-b1 bg-cabina-s3 p-[3px]" role="group" aria-label={t("receiving.dashboard.today")}>
            <span className="rounded-md bg-cabina-s1 px-3 py-1 text-[12.5px] font-medium text-cabina-t1 shadow-card">{t("receiving.dashboard.today")}</span>
            <button type="button" disabled className="px-3 py-1 text-[12.5px] text-cabina-t3">{t("receiving.dashboard.month")}</button>
            <button type="button" disabled className="px-3 py-1 text-[12.5px] text-cabina-t3">{t("receiving.dashboard.year")}</button>
          </div>
          {onExport ? (
            <button type="button" onClick={onExport} className={`inline-flex h-8 items-center gap-1.5 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium ${cabinaFocus}`}>
              <Download className="h-3.5 w-3.5" aria-hidden />
              {t("receiving.dashboard.export")}
            </button>
          ) : null}
        </div>
      </div>
      {children}
    </div>
  );
}

function FrameLink({ href, active, label }: { href: string; active: boolean; label: string }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`rounded-lg px-3 py-1 text-[13px] ${cabinaFocus} ${active ? "bg-cabina-t1 font-semibold text-th-tx" : "text-cabina-t2"}`}
    >
      {label}
    </Link>
  );
}
