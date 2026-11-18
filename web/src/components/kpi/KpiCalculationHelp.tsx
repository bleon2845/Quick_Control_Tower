"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

type HelpItem = { title: string; body: string };

function normalizeHelp(
  help: HelpItem[] | HelpItem | null | undefined,
): HelpItem[] {
  if (!help) return [];
  return Array.isArray(help) ? help : [help];
}

export default function KpiCalculationHelp({
  items,
  includeInFull = false,
}: {
  items?: HelpItem[] | HelpItem | null;
  includeInFull?: boolean;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const sections = useMemo(() => {
    const extras = normalizeHelp(items);
    const seen = new Set(extras.map((item) => item.title));
    const base: HelpItem[] = [
      {
        title: t("kpi.help.onTimeGrossNetTitle"),
        body: t("kpi.help.onTimeGrossNetBody"),
      },
    ];
    if (includeInFull) {
      base.push({
        title: t("kpi.help.inFullGrossNetTitle"),
        body: t("kpi.help.inFullGrossNetBody"),
      });
    }
    return [...base.filter((item) => !seen.has(item.title)), ...extras];
  }, [includeInFull, items, t]);

  if (sections.length === 0) return null;

  return (
    <div className="mb-6 rounded-[6px] border border-ledger-rule bg-ledger-surface">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left"
      >
        <span className="text-sm font-semibold text-ledger-ink">
          {includeInFull ? t("kpi.help.sectionTitle") : t("kpi.help.onTimeSectionTitle")}
        </span>
        {open ? (
          <ChevronDown className="h-4 w-4 shrink-0 text-ledger-ink-2" aria-hidden />
        ) : (
          <ChevronRight className="h-4 w-4 shrink-0 text-ledger-ink-2" aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-ledger-rule px-4 py-4">
          {sections.map((item) => (
            <div key={item.title}>
              <p className="text-sm font-semibold text-ledger-ink">{item.title}</p>
              <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-ledger-ink-2">
                {item.body.replace(/\*\*/g, "")}
              </p>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
