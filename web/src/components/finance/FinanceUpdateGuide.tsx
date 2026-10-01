"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function FinanceUpdateGuide() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <div className="mb-6 overflow-hidden rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/90 to-quick-black/80">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left sm:px-5"
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-quick-yellow/25 bg-quick-yellow/10">
            <Info className="h-4 w-4 text-quick-yellow" aria-hidden />
          </span>
          <span className="font-display text-sm font-bold uppercase tracking-wider text-white">
            {t("finance.updateGuide.title")}
          </span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-quick-yellow/80" aria-hidden />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-quick-yellow/80" aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-white/10 px-4 py-4 text-sm leading-relaxed text-quick-gray-light sm:px-5">
          <p>{t("finance.updateGuide.intro")}</p>
          <ul className="space-y-3">
            <li>
              <p className="font-semibold text-white">
                QuickBooks · <span className="tabular-nums text-quick-yellow">01:00</span>
              </p>
              <p>{t("finance.updateGuide.qboWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-white">
                Primus · <span className="tabular-nums text-quick-yellow">01:15</span>
              </p>
              <p>{t("finance.updateGuide.primusWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-white">
                QuickApp · <span className="tabular-nums text-quick-yellow">01:20</span>
              </p>
              <p>{t("finance.updateGuide.quickappWindow")}</p>
            </li>
          </ul>
          <div>
            <p className="mb-1 font-semibold uppercase tracking-wide text-quick-yellow/90">
              {t("finance.updateGuide.nextMonthTitle")}
            </p>
            <p>{t("finance.updateGuide.nextMonthBody")}</p>
          </div>
          <p>{t("finance.updateGuide.emergency")}</p>
        </div>
      ) : null}
    </div>
  );
}
