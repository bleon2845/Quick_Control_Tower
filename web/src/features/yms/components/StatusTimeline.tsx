"use client";

import { formatSiteDate, formatSiteTime } from "@/features/yms/model/format";
import type { StateDuration, StatusHistoryItem } from "@/features/yms/model/types";

type StatusTimelineProps = {
  items: StateDuration[];
  history?: StatusHistoryItem[];
  timeZone: string;
  locale: string;
  statusLabels: Record<string, string>;
  revertLabel: string;
  minutesLabel: string;
};

export function StatusTimeline({
  items,
  history = [],
  timeZone,
  locale,
  statusLabels,
  revertLabel,
  minutesLabel,
}: StatusTimelineProps) {
  if (items.length === 0) return null;
  const revertAt = new Set(history.filter((item) => item.is_revert).map((item) => item.occurred_at));
  return (
    <ol className="space-y-2">
      {items.map((item) => {
        const isRevert = revertAt.has(item.entered_at);
        return (
          <li key={`${item.status}-${item.entered_at}`} className="flex items-start gap-3">
            <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-cabina-y" aria-hidden />
            <div className="min-w-0">
              <p className="text-[13px] font-semibold text-cabina-t1">
                {statusLabels[item.status] ?? item.status}
                {isRevert ? (
                  <span className="ml-2 text-[11px] font-medium text-cabina-warn">{revertLabel}</span>
                ) : null}
              </p>
              <p className="text-[12px] text-cabina-t2">
                {formatSiteDate(item.entered_at, timeZone, locale)}{" "}
                {formatSiteTime(item.entered_at, timeZone, locale)}
                {item.minutes != null ? ` · ${minutesLabel.replace("{n}", String(item.minutes))}` : ""}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
