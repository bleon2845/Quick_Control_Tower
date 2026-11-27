"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { linkIsActive, type NavModule } from "@/features/platform/model/navigation";
import { MODULE_ICONS } from "@/features/platform/components/module-icons";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type MobileNavProps = {
  modules: NavModule[];
  pathname: string;
  label: string;
  closeLabel: string;
  onClose: () => void;
  t: (key: string) => string;
};

export function MobileNav({ modules, pathname, label, closeLabel, onClose, t }: MobileNavProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    const panel = panelRef.current;
    const previous = document.activeElement as HTMLElement | null;
    panel?.querySelector<HTMLElement>("a, button")?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      previous?.focus();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-40 min-[861px]:hidden">
      <button type="button" className="absolute inset-0 bg-menu-scrim" aria-label={closeLabel} onClick={onClose} />
      <div ref={panelRef} role="dialog" aria-modal="true" aria-label={label} className="absolute left-4 right-4 top-[76px] max-h-[calc(100%-96px)] overflow-auto rounded-2xl bg-bar-bg p-3 text-th-tx shadow-bar">
        <nav className="flex flex-col gap-2" aria-label={label}>
          {modules.map((module) => {
            const Icon = MODULE_ICONS[module.id];
            if (module.links.length === 0) {
              const active = pathname === module.href || (module.id !== "home" && pathname.startsWith(module.href));
              return (
                <Link key={module.id} href={module.href} onClick={onClose} className={`flex items-center gap-2 rounded-xl px-3 py-2 text-[14px] font-semibold ${cabinaFocus} ${active ? "bg-bar-act text-bar-act-tx" : "text-th-tx"}`}>
                  {Icon ? <Icon className="h-4 w-4" aria-hidden /> : null}
                  {t(module.labelKey)}
                </Link>
              );
            }
            return (
              <section key={module.id} className="rounded-xl bg-bar-open p-2">
                <p className="flex items-center gap-2 px-2 py-1 text-[13px] font-semibold text-cabina-y">
                  {Icon ? <Icon className="h-4 w-4" aria-hidden /> : null}
                  {t(module.labelKey)}
                </p>
                {module.links.map((link) => (
                  <Link
                    key={link.id}
                    href={link.href}
                    onClick={onClose}
                    aria-current={linkIsActive(pathname, link) ? "page" : undefined}
                    className={`block rounded-lg px-3 py-2 text-[13px] ${cabinaFocus} ${linkIsActive(pathname, link) ? "bg-bar-act font-semibold text-bar-act-tx" : "text-th-tx"}`}
                  >
                    {t(link.labelKey)}
                  </Link>
                ))}
              </section>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
