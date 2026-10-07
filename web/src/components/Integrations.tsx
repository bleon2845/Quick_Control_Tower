"use client";

import { ArrowRightLeft, CheckCircle2 } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const integrationKeys = ["mintsoft", "primus", "quickbooks", "bigin", "api", "more"] as const;
const initials = ["MS", "PR", "QB", "BG", "API", "+"];

export default function Integrations() {
  const { t } = useTranslation();

  return (
    <section id="integraciones" className="scroll-mt-20 pt-16 sm:pt-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-mid">
              {t("integrations.section")}
            </p>
            <h2 className="mt-1.5 font-serif text-3xl font-normal tracking-tight text-ledger-ink sm:text-4xl">
              {t("integrations.title")} {t("integrations.titleHighlight")}
            </h2>
            <p className="mt-2 max-w-3xl text-[15px] leading-relaxed text-ledger-ink-2">
              {t("integrations.subtitle")}
            </p>
          </div>

          <div className="inline-flex items-center gap-2 self-start rounded-md border border-ledger-rule bg-ledger-surface px-3 py-2 text-[12.5px] font-semibold text-ledger-ink lg:self-auto">
            <ArrowRightLeft className="h-4 w-4 text-ledger-mid" />
            {t("integrations.bidirectional")}
          </div>
        </div>

        <div className="mt-7 grid gap-[18px] sm:grid-cols-2 lg:grid-cols-3">
          {integrationKeys.map((key, index) => (
            <div
              key={key}
              className="group flex items-start gap-3.5 rounded-xl border border-ledger-rule bg-ledger-surface p-[18px] transition duration-300 hover:border-quick-yellow hover:shadow-[0_0_0_1px_#FDD402,0_12px_28px_rgba(28,27,25,0.1)]"
            >
              <div className="grid h-[52px] w-[52px] shrink-0 place-items-center rounded-[10px] bg-quick-yellow text-[13px] font-bold text-ledger-ink transition-transform duration-300 group-hover:scale-110">
                {initials[index]}
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <h3 className="text-[15px] font-semibold text-ledger-ink">
                    {t(`integrations.items.${key}.name`)}
                  </h3>
                  <CheckCircle2 className="h-4 w-4 text-ledger-pos opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
                </div>
                <span className="mt-0.5 block text-[10.5px] font-semibold uppercase tracking-wider text-ledger-mid">
                  {t(`integrations.items.${key}.category`)}
                </span>
                <p className="mt-1 text-[13px] text-ledger-ink-2">
                  {t(`integrations.items.${key}.description`)}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
