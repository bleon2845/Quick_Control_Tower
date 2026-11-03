"use client";

import type { OperationalHourlyView } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { HOURLY_COLORS, panelClass } from "./hourlyFormat";

type Props = {
  priority: OperationalHourlyView["priority"];
  invalidPickingCount: number;
};

const TIER_KEYS: Record<string, [string, string]> = {
  "Priority Urgent": ["urgent", "urgentHint"],
  "Priority 1": ["p1", "p1Hint"],
  "Priority 2": ["p2", "p2Hint"],
  "Priority 3": ["p3", "p3Hint"],
};

export default function OperationalHourlyPriority({ priority, invalidPickingCount }: Props) {
  const { t } = useTranslation();
  const total = Math.max(priority.total, 1);

  return (
    <div className={`${panelClass} flex flex-col`}>
      <div className="flex items-baseline justify-between gap-3 px-4 pt-3">
        <h3 className="font-serif text-lg font-normal text-ledger-ink">{t("operationalOverview.hourly.priorityTitle")}</h3>
        <small className="text-xs tabular-nums text-ledger-ink-3">
          {priority.total.toLocaleString()} {t("operationalOverview.hourly.orders")}
        </small>
      </div>
      <div className="flex flex-1 flex-col px-4 pb-4 pt-2.5">
        <div className="flex items-baseline gap-2">
          <span className="text-[40px] font-semibold leading-none tracking-tight tabular-nums text-ledger-neg">
            {priority.mustShipToday.toLocaleString()}
          </span>
          <span className="font-semibold text-ledger-ink">{t("operationalOverview.hourly.mustShipToday")}</span>
        </div>
        <div className="my-2.5 flex h-2.5 gap-0.5 overflow-hidden rounded-full">
          {priority.tiers.map((tier) => (
            <i
              key={tier.key}
              className="block"
              style={{ width: `${(tier.count / total) * 100}%`, background: HOURLY_COLORS.priority[tier.key] }}
            />
          ))}
        </div>
        <dl className="grid grid-cols-[1fr_auto_auto] gap-x-2.5 gap-y-1.5 text-[12.5px] text-ledger-ink-2">
          {priority.tiers.map((tier) => {
            const [label, hint] = TIER_KEYS[tier.key] ?? [tier.key, ""];
            return (
              <div key={tier.key} className="contents">
                <dt className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-[2px]" style={{ background: HOURLY_COLORS.priority[tier.key] }} />
                  {t(`operationalOverview.hourly.${label}`)}
                </dt>
                <span className="text-[11.5px] text-ledger-ink-3">{hint ? t(`operationalOverview.hourly.${hint}`) : ""}</span>
                <dd className="text-right font-semibold tabular-nums text-ledger-ink">{tier.count.toLocaleString()}</dd>
              </div>
            );
          })}
        </dl>
        <p className="mt-3 border-t border-ledger-rule-soft pt-2.5 text-[11.5px] text-ledger-ink-3">
          {t("operationalOverview.hourly.priorityRule")}
        </p>
        <div className="mt-auto grid grid-cols-[1fr_auto] gap-x-2.5 gap-y-1 pt-2.5 text-xs">
          <span className="text-ledger-ink-2">{t("operationalOverview.hourly.mustShipUnprocessed")}</span>
          <b className="tabular-nums text-ledger-ink">{priority.mustShipUnprocessed}</b>
          <span className="text-ledger-ink-2">{t("operationalOverview.hourly.mustShipInProcess")}</span>
          <b className="tabular-nums text-ledger-ink">{priority.mustShipInProcess}</b>
          <span className="text-ledger-ink-2">{t("operationalOverview.invalidPickingTitle")}</span>
          <b className="tabular-nums text-ledger-neg">{invalidPickingCount.toLocaleString()}</b>
        </div>
      </div>
    </div>
  );
}
