"use client";

import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

export function BillingGuide() {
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
    <section className="mb-4 overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className={`flex w-full items-center justify-between gap-3 px-4 py-3 text-left ${cabinaFocus}`}
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          <Info className="h-4 w-4 shrink-0 text-cabina-t2" strokeWidth={1.75} aria-hidden />
          <span className="text-[13.5px] font-semibold text-cabina-t1">{t("finance.billingGuide.title")}</span>
        </span>
        {open ? <ChevronUp className="h-4 w-4 text-cabina-t3" aria-hidden /> : <ChevronDown className="h-4 w-4 text-cabina-t3" aria-hidden />}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-cabina-b1 px-4 py-4 text-[13px] leading-relaxed text-cabina-t2">
          <p>{t("finance.billingGuide.intro")}</p>
          <GuideItem title={t("finance.billingGuide.linesTitle")} body={t("finance.billingGuide.linesBody")} />
          <GuideItem title={t("finance.billingGuide.unitsTitle")} body={t("finance.billingGuide.unitsBody")} />
          <GuideItem title={t("finance.billingGuide.goodsTitle")} body={t("finance.billingGuide.goodsBody")} />
          <div>
            <p className="mb-1 font-semibold text-cabina-t1">{t("finance.billingGuide.assignTitle")}</p>
            <ul className="list-disc space-y-2 pl-5">
              <li>{t("finance.billingGuide.assignPallet")}</li>
              <li>{t("finance.billingGuide.assignCarton")}</li>
              <li>{t("finance.billingGuide.assignContainer")}</li>
              <li>{t("finance.billingGuide.assignLines")}</li>
              <li>{t("finance.billingGuide.assignPicking")}</li>
              <li>{t("finance.billingGuide.assignExtra")}</li>
            </ul>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function GuideItem({ title, body }: { title: string; body: string }) {
  return (
    <div>
      <p className="mb-1 font-semibold text-cabina-t1">{title}</p>
      <p>{body}</p>
    </div>
  );
}
