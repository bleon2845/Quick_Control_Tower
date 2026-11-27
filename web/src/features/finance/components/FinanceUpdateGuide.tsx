"use client";

import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

export function FinanceUpdateGuide() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="mb-4 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className={`flex w-full items-center justify-between gap-3 px-4 py-3 text-left ${cabinaFocus}`}
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          <Info className="h-4 w-4 shrink-0 text-cabina-t2" strokeWidth={1.75} aria-hidden />
          <span className="text-[13.5px] font-semibold text-cabina-t1">{t("finance.updateGuide.title")}</span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-cabina-t2" aria-hidden />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-cabina-t2" aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-cabina-b1 px-4 py-4 text-[13px] leading-relaxed text-cabina-t2">
          <p>{t("finance.updateGuide.intro")}</p>
          <ul className="space-y-3">
            <li>
              <p className="font-semibold text-cabina-t1">
                QuickBooks · <span className="tabular-nums">01:00</span>
              </p>
              <p>{t("finance.updateGuide.qboWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-cabina-t1">
                Primus · <span className="tabular-nums">01:15</span>
              </p>
              <p>{t("finance.updateGuide.primusWindow")}</p>
            </li>
            <li>
              <p className="font-semibold text-cabina-t1">
                QuickApp · <span className="tabular-nums">01:20</span>
              </p>
              <p>{t("finance.updateGuide.quickappWindow")}</p>
            </li>
          </ul>
          <div>
            <p className="mb-1 font-semibold text-cabina-t1">{t("finance.updateGuide.nextMonthTitle")}</p>
            <p>{t("finance.updateGuide.nextMonthBody")}</p>
          </div>
          <p>{t("finance.updateGuide.emergency")}</p>
        </div>
      ) : null}
    </div>
  );
}
