"use client";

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
    <div className="glass-card px-4 py-3">
      <h4 className="mb-2 text-sm font-semibold text-white">{t("finance.complianceGauges")}</h4>
      <div className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
        <GaugeStat label={t("finance.workDays")} value={String(gauges.workDays)} />
        <GaugeStat label={t("finance.cutoffDays")} value={String(gauges.cutoffDays)} />
        <GaugeStat label={t("finance.remainingDays")} value={String(gauges.remainingWorkDays)} />
        <div className="col-span-2 sm:col-span-1">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
            {t("finance.pctExecution")}
          </p>
          <div className="mt-1 h-2 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-quick-yellow to-emerald-400 transition-all duration-500"
              style={{ width: `${Math.min(100, pct)}%` }}
            />
          </div>
          <p className="mt-0.5 text-base font-bold text-quick-yellow">{formatPct(pct)}</p>
        </div>
      </div>
    </div>
  );
}

function GaugeStat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">{label}</p>
      <p className="font-display text-xl font-bold leading-tight text-white">{value}</p>
    </div>
  );
}
