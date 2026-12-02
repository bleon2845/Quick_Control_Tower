"use client";

import Link from "next/link";
import { useEffect, useId, useRef } from "react";
import { NAV_GROUPS, type NavModule } from "@/features/platform/model/navigation";
import { LINK_ICONS } from "@/features/platform/components/module-icons";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type ModuleMenuProps = {
  module: NavModule;
  label: string;
  left: number;
  caret: number;
  onClose: () => void;
  t: (key: string) => string;
};

export function ModuleMenu({ module, label, left, caret, onClose, t }: ModuleMenuProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    const panel = panelRef.current;
    const previous = document.activeElement as HTMLElement | null;
    const items = () =>
      panel ? [...panel.querySelectorAll<HTMLElement>("a, button")].filter((node) => !node.hasAttribute("disabled")) : [];
    items()[0]?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab" || !panel) return;
      const nodes = items();
      if (nodes.length === 0) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      previous?.focus();
    };
  }, []);

  return (
    <>
      <button type="button" className="fixed inset-0 z-40 bg-menu-scrim" aria-label={t("platformChrome.closeMenu")} onClick={onClose} />
      <div
        ref={panelRef}
        id={`${module.id}-menu`}
        role="dialog"
        aria-modal="false"
        aria-labelledby={titleId}
        className="fixed top-[76px] z-50 w-[min(1040px,calc(100%-32px))] rounded-2xl border border-menu-border bg-menu-bg shadow-menu"
        style={{ left }}
      >
        <span
          className="absolute -top-1.5 h-3 w-3 rotate-45 border-l border-t border-menu-border bg-menu-bg"
          style={{ left: caret }}
          aria-hidden
        />
        <div className="grid gap-4 p-5 min-[861px]:grid-cols-3">
          {NAV_GROUPS.map((group) => {
            const links = module.links.filter((link) => link.group === group);
            if (links.length === 0) return null;
            return (
              <section key={group} aria-label={t(`platformChrome.${group}`)}>
                <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-cabina-t2">
                  {t(`platformChrome.${group}`)}
                </h3>
                <ul className="space-y-1">
                  {links.map((link) => {
                    const Icon = LINK_ICONS[link.id];
                    return (
                      <li key={link.id}>
                        <Link
                          href={link.href}
                          onClick={onClose}
                          className={`flex gap-3 rounded-xl px-2 py-2 hover:bg-menu-hover ${cabinaFocus}`}
                        >
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-menu-box text-cabina-t1">
                            {Icon ? <Icon className="h-4 w-4" aria-hidden /> : null}
                          </span>
                          <span className="min-w-0">
                            <span className="block text-[14px] font-semibold text-cabina-t1">{t(link.labelKey)}</span>
                            <span className="block text-[12.5px] text-cabina-t2">{t(link.descriptionKey)}</span>
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </section>
            );
          })}
        </div>
        <footer className="flex h-[42px] items-center justify-between gap-3 border-t border-menu-line px-5 text-[12px] text-cabina-t2">
          <p>
            <span className="font-mono text-cabina-t1">G</span> {t("platformChrome.shortcut")}
          </p>
          <Link href={module.href} onClick={onClose} className={`font-semibold text-cabina-t1 ${cabinaFocus}`}>
            {t("platformChrome.openDashboard")}
          </Link>
        </footer>
        <h2 id={titleId} className="sr-only">
          {label}
        </h2>
      </div>
    </>
  );
}
