"use client";

import Link from "next/link";
import { linkIsActive, type NavModule } from "@/features/platform/model/navigation";
import { MODULE_ICONS } from "@/features/platform/components/module-icons";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ModuleSubnavProps = {
  module: NavModule | null;
  pathname: string;
  label: string;
  t: (key: string) => string;
};

export function ModuleSubnav({ module, pathname, label, t }: ModuleSubnavProps) {
  if (!module || module.links.length === 0) return null;
  const Icon = MODULE_ICONS[module.id];
  return (
    <div className="mb-3 flex flex-wrap items-center gap-3 px-3 sm:px-5">
      <span className="flex h-[30px] w-[30px] items-center justify-center rounded-lg bg-cabina-y text-cabina-on-y">
        {Icon ? <Icon className="h-4 w-4" strokeWidth={1.9} aria-hidden /> : null}
      </span>
      <span className="text-[14px] font-semibold text-cabina-t1">{label}</span>
      <span className="hidden h-[22px] w-px bg-cabina-b2 sm:block" aria-hidden />
      <nav className="flex max-w-full gap-1 overflow-x-auto rounded-[11px] border border-cabina-b1 bg-cabina-s1 p-[3px] shadow-card" aria-label={label}>
        {module.links.map((link) => {
          const active = linkIsActive(pathname, link);
          return (
            <Link
              key={link.id}
              href={link.href}
              aria-current={active ? "page" : undefined}
              className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-[13px] ${cabinaFocus} ${
                active ? "bg-bar-bg font-semibold text-th-tx" : "font-medium text-cabina-t2 hover:text-cabina-t1"
              }`}
            >
              {t(link.labelKey)}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
