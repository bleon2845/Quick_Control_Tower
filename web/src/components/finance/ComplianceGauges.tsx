"use client";

import { Calendar, Flag, Hourglass, Percent, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { FinanceComplianceGauges } from "@/types/finance";
import { formatPct } from "@/lib/kpiFormat";

type ComplianceGaugesProps = {
  gauges: FinanceComplianceGauges;
};

export default function ComplianceGauges({ gauges }: ComplianceGaugesProps) {
  const { t } = useTranslation();
  const pct = gauges.pctExecution;

  return (
    <div className="rounded-[3px] border border-ledger-rule bg-ledger-surface">
      <h4 className="border-b border-ledger-rule px-4 py-2 text-[13px] font-semibold text-ledger-ink">
        {t("finance.complianceGauges")}
      </h4>
      <div className="grid grid-cols-2 sm:grid-cols-4">
        <GaugeStat icon={Calendar} label={t("finance.workDays")} value={String(gauges.workDays)} />
        <GaugeStat icon={Flag} label={t("finance.cutoffDays")} value={String(gauges.cutoffDays)} />
        <GaugeStat
          icon={Hourglass}
          label={t("finance.remainingDays")}
          value={String(gauges.remainingWorkDays)}
        />
        <div className="px-4 py-3 sm:border-l sm:border-ledger-rule-soft">
          <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
            <Percent className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
            {t("finance.pctExecution")}
          </p>
          <p className="mt-1 font-serif text-[22px] font-normal leading-tight tabular-nums lining-nums text-ledger-ink">
            {formatPct(pct)}
          </p>
          <div className="mt-2 h-2 overflow-hidden rounded-[3px] bg-ledger-rule-soft">
            <div
              className="h-full bg-ledger-ink transition-all duration-500"
              style={{ width: `${Math.min(100, pct)}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

function GaugeStat({
  icon: Icon,
  label,
  value,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
}) {
  return (
    <div className="border-b border-ledger-rule-soft px-4 py-3 sm:border-b-0 sm:border-l sm:border-ledger-rule-soft sm:first:border-l-0">
      <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
        <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
        {label}
      </p>
      <p className="mt-1 font-serif text-[22px] font-normal leading-tight tabular-nums lining-nums text-ledger-ink">
        {value}
      </p>
    </div>
  );
}
