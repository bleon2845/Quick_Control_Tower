"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function BillingInboundGuide() {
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
            {t("finance.billingGuide.title")}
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
          <p>{t("finance.billingGuide.intro")}</p>
          <GuideItem title={t("finance.billingGuide.linesTitle")} body={t("finance.billingGuide.linesBody")} />
          <GuideItem title={t("finance.billingGuide.unitsTitle")} body={t("finance.billingGuide.unitsBody")} />
          <GuideItem title={t("finance.billingGuide.goodsTitle")} body={t("finance.billingGuide.goodsBody")} />
          <div>
            <p className="mb-1 font-semibold text-ledger-ink">{t("finance.billingGuide.assignTitle")}</p>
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
    </div>
  );
}

function GuideItem({ title, body }: { title: string; body: string }) {
  return (
    <div>
      <p className="mb-1 font-semibold text-ledger-ink">{title}</p>
      <p>{body}</p>
    </div>
  );
}
