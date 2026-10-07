"use client";

import { memo, useCallback, useState, type ComponentType } from "react";
import { ClipboardList, RefreshCw } from "lucide-react";
import { formatNumber } from "@/lib/kpiFormat";
import type {
  OperationalOverviewAccent,
  OperationalOverviewPriorityBreakdown,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type StatusIcon = ComponentType<{ className?: string; strokeWidth?: number; "aria-hidden"?: boolean }>;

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
  icon?: StatusIcon;
};

const accentEdge = {
  red: "border-l-ledger-neg",
  yellow: "border-l-[#FDD402]",
  green: "border-l-ledger-pos",
} as const;

const accentChip = {
  red: "bg-ledger-neg-bg text-ledger-neg",
  yellow: "bg-ledger-mid-bg text-ledger-mid",
  green: "bg-ledger-pos-bg text-ledger-pos",
} as const;

const priorityToneClass = {
  urgent: "bg-ledger-neg-bg text-ledger-neg",
  one: "bg-ledger-neg-bg text-ledger-neg",
  two: "bg-ledger-mid-bg text-ledger-mid",
  three: "bg-ledger-pos-bg text-ledger-pos",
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
  icon: Icon = ClipboardList,
}: OperationalStatusCardProps) {
  const { t } = useTranslation();
  const [flipped, setFlipped] = useState(false);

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
      className={`ops-status-flip-card group relative w-full overflow-hidden rounded-[6px] border border-ledger-rule border-l-[3px] bg-ledger-surface p-4 text-left shadow-[0_1px_2px_rgba(28,27,25,0.05)] [perspective:1000px] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#FDD402] ${accentEdge[accent]}`}
    >
      <div
        className={`ops-status-flip-inner relative grid transition-transform duration-500 [transform-style:preserve-3d] ${
          flipped ? "[transform:rotateY(180deg)]" : ""
        }`}
      >
        <div className="[grid-area:1/1] [backface-visibility:hidden]">
          <div className="flex items-start justify-between gap-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ledger-ink-2">
              {label}
            </p>
            <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] ${accentChip[accent]}`}>
              <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
            </span>
          </div>

          <div className="mt-3 flex items-end justify-between gap-3">
            <p className="font-sans text-[30px] font-semibold tabular-nums leading-none text-ledger-ink">
              {formatNumber(orderCount)}
            </p>
            <div className="space-y-0.5 text-right text-[11.5px] text-ledger-ink-2">
              {avgDurationLabel ? (
                <p>
                  {timeLabel}{" "}
                  <span className="font-semibold text-ledger-ink">{avgDurationLabel}</span>
                </p>
              ) : null}
              <p>
                {linesLabel}{" "}
                <span className="font-semibold text-ledger-ink">{formatNumber(lineCount)}</span>
              </p>
              <p>
                {unitsLabel}{" "}
                <span className="font-semibold text-ledger-ink">{formatNumber(itemQuantitySum)}</span>
              </p>
            </div>
          </div>

          <p className="mt-3 inline-flex items-center gap-1 text-[11px] text-ledger-ink-3">
            <RefreshCw className="h-[11px] w-[11px]" strokeWidth={1.75} aria-hidden />
            {t("operationalOverview.priorityBreakdownTitle")}
          </p>
        </div>

        <div className="[grid-area:1/1] [transform:rotateY(180deg)] [backface-visibility:hidden]">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ledger-ink-2">
            {t("operationalOverview.priorityBreakdownTitle")}
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            {priorityRows.map((row) => (
              <div
                key={row.key}
                className={`flex items-center justify-between gap-2 rounded-[4px] px-2 py-1.5 ${priorityToneClass[row.key]}`}
              >
                <span className="text-[11px] font-semibold">{row.label}</span>
                <span className="text-[15px] font-semibold tabular-nums">{formatNumber(row.count)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </button>
  );
}

export default memo(OperationalStatusCardInner);
