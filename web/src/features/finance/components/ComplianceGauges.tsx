"use client";

import { Calendar, Flag, Hourglass, Percent, type LucideIcon } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatPct } from "@/lib/kpiFormat";
import type { FinanceComplianceGauges } from "@/types/finance";

type ComplianceGaugesProps = {
  gauges: FinanceComplianceGauges;
};

export function ComplianceGauges({ gauges }: ComplianceGaugesProps) {
  const { t } = useTranslation();
  const pct = gauges.pctExecution;
  return (
    <section className="rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card" aria-label={t("finance.complianceGauges")}>
      <h3 className="border-b border-cabina-b1 px-4 py-3 text-[13.5px] font-semibold text-cabina-t1">{t("finance.complianceGauges")}</h3>
      <div className="grid grid-cols-4 divide-x divide-cabina-b1">
        <Gauge icon={Calendar} label={t("finance.workDays")} value={String(gauges.workDays)} />
        <Gauge icon={Flag} label={t("finance.cutoffDays")} value={String(gauges.cutoffDays)} />
        <Gauge icon={Hourglass} label={t("finance.remainingDays")} value={String(gauges.remainingWorkDays)} />
        <div className="px-4 py-3">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-cabina-t2">
            <Percent className="h-3.5 w-3.5" aria-hidden />
            {t("finance.pctExecution")}
          </p>
          <p className="mt-1 text-[22px] font-semibold tabular-nums text-cabina-t1">{formatPct(pct)}</p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-cabina-s3" aria-hidden>
            <div className="h-full rounded-full bg-cabina-y" style={{ width: `${Math.min(100, pct)}%` }} />
          </div>
          <p className="sr-only">{`${t("finance.pctExecution")} ${formatPct(pct)}`}</p>
        </div>
      </div>
    </section>
  );
}

function Gauge({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="px-4 py-3">
      <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-cabina-t2">
        <Icon className="h-3.5 w-3.5" aria-hidden />
        {label}
      </p>
      <p className="mt-1 text-[22px] font-semibold tabular-nums text-cabina-t1">{value}</p>
    </div>
  );
}
