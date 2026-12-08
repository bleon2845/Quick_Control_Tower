"use client";

import { useEffect, useId, useRef } from "react";
import { X } from "lucide-react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type DetailPanelProps = {
  open: boolean;
  title: string;
  closeLabel: string;
  onClose: () => void;
  children: React.ReactNode;
  /** Pie fijo fuera del scroll (p. ej. barra de acciones). */
  footer?: React.ReactNode;
  /** Overlay covers the page. Dock sits in a relative parent and becomes a bottom sheet under 768px. */
  presentation?: "overlay" | "dock";
  titleMono?: boolean;
  closeOnEscape?: boolean;
  /** Solo modo overlay: ancho del panel (por defecto max-w-md). */
  panelClassName?: string;
};

export function DetailPanel({
  open,
  title,
  closeLabel,
  onClose,
  children,
  footer,
  presentation = "overlay",
  titleMono = false,
  closeOnEscape = true,
  panelClassName = "max-w-md",
}: DetailPanelProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLElement>(null);
  const onCloseRef = useRef(onClose);
  const closeOnEscapeRef = useRef(closeOnEscape);
  onCloseRef.current = onClose;
  closeOnEscapeRef.current = closeOnEscape;

  useEffect(() => {
    if (!open || presentation === "dock") return;
    const panel = panelRef.current;
    const previous = document.activeElement as HTMLElement | null;
    const focusable = () =>
      panel
        ? [...panel.querySelectorAll<HTMLElement>("button, a, input, select, textarea, [tabindex]:not([tabindex='-1'])")].filter(
            (node) => !node.hasAttribute("disabled"),
          )
        : [];
    focusable()[0]?.focus();
    function onKey(event: KeyboardEvent) {
      if (!closeOnEscapeRef.current) return;
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab" || !panel) return;
      const items = focusable();
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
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
  }, [open, presentation]);

  if (!open) return null;

  const aside = (
      <aside
        ref={panelRef}
        role="dialog"
        aria-modal={presentation === "overlay"}
        aria-labelledby={titleId}
        className={
          presentation === "overlay"
            ? `absolute inset-y-0 right-0 flex w-full flex-col border-l border-cabina-b1 bg-cabina-s1 shadow-pop ${panelClassName}`
            : "pointer-events-auto absolute right-0 top-0 flex max-h-[calc(100%-10rem)] w-[340px] max-w-full flex-col overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card max-md:fixed max-md:inset-x-3 max-md:bottom-3 max-md:top-auto max-md:z-[70] max-md:max-h-[70dvh] max-md:w-auto"
        }
      >
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-cabina-b1 px-4">
          <h2 id={titleId} className={`truncate text-[22px] font-semibold tracking-[-0.02em] text-cabina-t1 ${titleMono ? "font-mono text-[18px]" : ""}`}>
            {title}
          </h2>
          <button type="button" onClick={onClose} aria-label={closeLabel} className={`flex h-8 w-8 items-center justify-center rounded-lg text-cabina-t2 ${cabinaFocus}`}>
            <X className="h-4 w-4" aria-hidden />
          </button>
        </header>
        <div className="min-h-0 flex-1 overflow-auto p-4">{children}</div>
        {footer ? <div className="shrink-0">{footer}</div> : null}
      </aside>
  );

  if (presentation === "dock") return aside;

  return (
    <div className="fixed inset-0 z-[80]">
      <button type="button" className="absolute inset-0 bg-menu-scrim" aria-label={closeLabel} onClick={onClose} />
      {aside}
    </div>
  );
}
