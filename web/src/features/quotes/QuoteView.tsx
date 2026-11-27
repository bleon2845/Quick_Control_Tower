"use client";

import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { GrafitoQuoteRequest } from "@/features/quotes/components/QuoteRequestForm";
import { useTranslation } from "@/i18n/LanguageProvider";

type QuoteViewProps = {
  open: boolean;
  onClose: () => void;
};

function trapFocus(container: HTMLElement, event: KeyboardEvent) {
  if (event.key !== "Tab") return;
  const nodes = [...container.querySelectorAll<HTMLElement>("a, button, input, select, textarea")]
    .filter((node) => !node.hasAttribute("disabled") && node.tabIndex !== -1);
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

export function QuoteView({ open, onClose }: QuoteViewProps) {
  const { t } = useTranslation();
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.body.dataset.overlayOpen = "quote";
    const node = dialogRef.current;
    node?.querySelector<HTMLElement>("input, button, select, textarea")?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (node) trapFocus(node, event);
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      delete document.body.dataset.overlayOpen;
      document.removeEventListener("keydown", onKey);
    };
  }, [onClose, open]);

  if (!open || typeof document === "undefined") return null;

  return createPortal(
    <>
    <div className="fixed inset-0 z-[80] bg-cabina-t1" aria-hidden />
    <div
      ref={dialogRef}
      id="quote"
      role="dialog"
      aria-modal="true"
      aria-labelledby="quote-title"
      data-scene-hold
      data-landing-scene="word"
      className="fixed inset-0 z-[100] overflow-y-auto bg-transparent font-plex text-grafito-d1"
    >
      <button
        type="button"
        onClick={onClose}
        aria-label={t("landing.chrome.quoteClose")}
        className="absolute right-4 top-4 z-10 grid h-10 w-10 place-items-center rounded-[10px] text-grafito-d1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
      >
        <X className="h-5 w-5" aria-hidden />
      </button>
      <GrafitoQuoteRequest embedded />
    </div>
    </>,
    document.body,
  );
}
