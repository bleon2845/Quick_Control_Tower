"use client";

import { useEffect, useState } from "react";
import { Truck, X } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useQuoteSession } from "@/features/quotes/quote-session";

const SEEN_KEY = "qct-bub";

export function QuoteFab() {
  const { t } = useTranslation();
  const { openQuote, quoteOpen } = useQuoteSession();
  const [bubble, setBubble] = useState(false);

  useEffect(() => {
    let seen = false;
    try {
      seen = sessionStorage.getItem(SEEN_KEY) === "1";
    } catch {
      seen = false;
    }
    if (seen) return;
    const show = window.setTimeout(() => {
      setBubble(true);
      try {
        sessionStorage.setItem(SEEN_KEY, "1");
      } catch {
        // The message still appears; it just may repeat next view.
      }
    }, 5000);
    const hide = window.setTimeout(() => setBubble(false), 12000);
    return () => {
      window.clearTimeout(show);
      window.clearTimeout(hide);
    };
  }, []);

  const dismiss = () => {
    setBubble(false);
    try {
      sessionStorage.setItem(SEEN_KEY, "1");
    } catch {
      // The message simply stays dismissed for this view.
    }
  };

  if (quoteOpen) return null;

  return (
    <div className="fixed bottom-6 right-6 z-40 flex flex-col items-end gap-2.5 max-[560px]:bottom-4 max-[560px]:right-4">
      {bubble ? (
        <div className="relative w-[min(280px,calc(100vw-96px))] rounded-2xl border border-grafito-line bg-grafito-ink2 px-4 py-3 pr-9 text-grafito-d1 shadow-pop">
          <button
            type="button"
            onClick={dismiss}
            aria-label={t("landing.chrome.fabClose")}
            className="absolute right-2 top-2 grid h-7 w-7 place-items-center rounded-lg text-grafito-d2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
          >
            <X className="h-3.5 w-3.5" aria-hidden />
          </button>
          <button type="button" onClick={openQuote} className="block text-left">
            <b className="block text-sm font-semibold">{t("landing.chrome.fabTitle")}</b>
            <span className="mt-1 block text-[13px] text-grafito-d2">{t("landing.chrome.fabBody")}</span>
          </button>
        </div>
      ) : null}
      <button
        type="button"
        onClick={openQuote}
        className="inline-flex h-12 items-center gap-2 rounded-full bg-cabina-y px-4 text-sm font-semibold text-cabina-on-y shadow-pop hover:bg-cabina-y-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y"
      >
        <Truck className="h-5 w-5" aria-hidden />
        {t("landing.chrome.nav.quote")}
      </button>
    </div>
  );
}
