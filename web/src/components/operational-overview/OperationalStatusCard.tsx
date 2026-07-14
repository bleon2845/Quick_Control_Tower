"use client";

import { memo, useCallback, useState } from "react";
import { formatNumber } from "@/lib/kpiFormat";
import type {
  OperationalOverviewAccent,
  OperationalOverviewPriorityBreakdown,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalStatusCardProps = {
  label: string;
  orderCount: number;
  lineCount: number;
  itemQuantitySum: number;
  avgDurationLabel?: string | null;
  accent: OperationalOverviewAccent;
  priorityBreakdown: OperationalOverviewPriorityBreakdown;
  timeLabel: string;
  linesLabel: string;
  unitsLabel: string;
};

const accentStyles = {
  yellow: {
    card: "border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/15 to-quick-black/60",
    dot: "bg-quick-yellow",
    detail: "text-quick-gray-light",
  },
  green: {
    card: "border-emerald-400/35 bg-gradient-to-br from-emerald-400/10 to-quick-black/60",
    dot: "bg-emerald-400",
    detail: "text-quick-gray-light",
  },
  red: {
    card: "border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60",
    dot: "bg-red-400",
    detail: "text-quick-gray-light",
  },
} as const;

const priorityToneClass = {
  urgent: "text-red-400",
  one: "text-red-400",
  two: "text-quick-yellow",
  three: "text-emerald-400",
} as const;

function OperationalStatusCardInner({
  label,
  orderCount,
  lineCount,
  itemQuantitySum,
  avgDurationLabel,
  accent,
  priorityBreakdown,
  timeLabel,
  linesLabel,
  unitsLabel,
}: OperationalStatusCardProps) {
  const { t } = useTranslation();
  const [flipped, setFlipped] = useState(false);
  const style = accentStyles[accent];

  const toggleFlip = useCallback(() => {
    setFlipped((current) => !current);
  }, []);

  const priorityRows = [
    { key: "urgent", label: t("operationalOverview.priorityShortUrgent"), count: priorityBreakdown.priorityUrgent },
    { key: "one", label: t("operationalOverview.priorityShortOne"), count: priorityBreakdown.priority1 },
    { key: "two", label: t("operationalOverview.priorityShortTwo"), count: priorityBreakdown.priority2 },
    { key: "three", label: t("operationalOverview.priorityShortThree"), count: priorityBreakdown.priority3 },
  ] as const;

  return (
    <button
      type="button"
      onClick={toggleFlip}
      aria-pressed={flipped}
      className={`ops-status-flip-card group relative w-full text-left [perspective:1000px] focus:outline-none focus-visible:ring-2 focus-visible:ring-quick-yellow/60 ${style.card} overflow-hidden rounded-xl border p-4 sm:p-5`}
    >
      <span className={`absolute right-3 top-3 h-2 w-2 rounded-full ${style.dot} opacity-80`} />

      <div
        className={`ops-status-flip-inner relative grid transition-transform duration-500 [transform-style:preserve-3d] ${
          flipped ? "[transform:rotateY(180deg)]" : ""
        }`}
      >
        <div className="[grid-area:1/1] [backface-visibility:hidden]">
          <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
            {label}
          </p>

          <div className="mt-3 flex items-end justify-between gap-4">
            <p className="font-display text-4xl font-bold leading-none text-white sm:text-5xl">
              {formatNumber(orderCount)}
            </p>

            <div className={`space-y-1 text-right text-xs ${style.detail}`}>
              {avgDurationLabel ? (
                <p>
                  {timeLabel}:{" "}
                  <span className="font-semibold text-white">{avgDurationLabel}</span>
                </p>
              ) : null}
              <p>
                {linesLabel}:{" "}
                <span className="font-semibold text-white">{formatNumber(lineCount)}</span>
              </p>
              <p>
                {unitsLabel}:{" "}
                <span className="font-semibold text-white">{formatNumber(itemQuantitySum)}</span>
              </p>
            </div>
          </div>
        </div>

        <div className="[grid-area:1/1] [transform:rotateY(180deg)] [backface-visibility:hidden]">
          <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
            {t("operationalOverview.priorityBreakdownTitle")}
          </p>
          <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2">
            {priorityRows.map((row) => (
              <div key={row.key} className="flex items-center justify-between gap-2">
                <span className={`text-xs font-semibold ${priorityToneClass[row.key]}`}>
                  {row.label}
                </span>
                <span className={`font-display text-lg font-bold ${priorityToneClass[row.key]}`}>
                  {formatNumber(row.count)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </button>
  );
}

export default memo(OperationalStatusCardInner);
