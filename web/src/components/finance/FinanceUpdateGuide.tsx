"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function FinanceUpdateGuide() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  return (
    <div className="mb-6 overflow-hidden rounded-[3px] border border-ledger-rule bg-ledger-surface">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left sm:px-5"
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          <Info className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.75} aria-hidden />
          <span className="text-sm font-semibold tracking-wide text-ledger-ink">
            {t("finance.updateGuide.title")}
          </span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-ledger-ink-3" strokeWidth={1.75} aria-hidden />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-ledger-ink-3" strokeWidth={1.75} aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-ledger-rule px-4 py-4 text-sm leading-relaxed text-ledger-ink-2 sm:px-5">
          <p>{t("finance.updateGuide.intro")}</p>
          <ul className="space-y-3">
            <li>
              <p className="font-semibold text-ledger-ink">
                QuickBooks · <span className="font-bold tabular-nums text-ledger-ink">01:00</span>
              </p>
              <p>{t("finance.updateGuide.qboWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-ledger-ink">
                Primus · <span className="font-bold tabular-nums text-ledger-ink">01:15</span>
              </p>
              <p>{t("finance.updateGuide.primusWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-ledger-ink">
                QuickApp · <span className="font-bold tabular-nums text-ledger-ink">01:20</span>
              </p>
              <p>{t("finance.updateGuide.quickappWindow")}</p>
            </li>
          </ul>
          <div>
            <p className="mb-1 font-semibold uppercase tracking-wide text-ledger-ink">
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
