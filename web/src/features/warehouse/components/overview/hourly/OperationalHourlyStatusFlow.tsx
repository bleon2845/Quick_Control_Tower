"use client";

import { useMemo, useState } from "react";
import { ChevronRight } from "lucide-react";
import type {
  OperationalHourlyView,
  OperationalOverviewPriorityBreakdown,
  OperationalOverviewSection,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { fmt, formatHours, HOURLY_COLORS, panelClass, Sparkline } from "./hourlyFormat";
import { StatusGlyph } from "./hourlyStatusMarks";

type Props = { data: OperationalHourlyView; sections: OperationalOverviewSection[] };

const EMPTY_BREAKDOWN: OperationalOverviewPriorityBreakdown = {
  priorityUrgent: 0,
  priority1: 0,
  priority2: 0,
  priority3: 0,
};

const PRIORITY_ROWS: { key: keyof OperationalOverviewPriorityBreakdown; labelKey: string; tone: string }[] = [
  { key: "priorityUrgent", labelKey: "priorityShortUrgent", tone: "bg-cabina-neg/10 text-cabina-neg" },
  { key: "priority1", labelKey: "priorityShortOne", tone: "bg-cabina-neg/10 text-cabina-neg" },
  { key: "priority2", labelKey: "priorityShortTwo", tone: "bg-cabina-y-soft text-cabina-warn" },
  { key: "priority3", labelKey: "priorityShortThree", tone: "bg-cabina-pos/10 text-cabina-pos" },
];

const GROUP_BORDER: Record<string, string> = {
  unprocessed: "var(--t1)",
  in_process: "var(--warn)",
  ready_to_ship: "var(--y)",
  finished: "var(--pos)",
};

const GROUP_SURFACE: Record<string, string> = {
  unprocessed: "bg-cabina-s2",
  in_process: "bg-cabina-warn/10",
  ready_to_ship: "bg-cabina-y-soft",
  finished: "bg-cabina-pos/10",
};

export default function OperationalHourlyStatusFlow({ data, sections }: Props) {
  const { t } = useTranslation();
  const [showPriority, setShowPriority] = useState(false);
  const flow = data.statusFlow;
  const breakdownByStatus = useMemo(() => {
    const map = new Map<string, OperationalOverviewPriorityBreakdown>();
    for (const section of sections) {
      for (const card of section.cards) map.set(card.status, card.priorityBreakdown);
    }
    return map;
  }, [sections]);
  const bottleneckStatus = data.bottleneck?.status ?? null;
  const previousCut = data.cuts.length >= 2 ? data.cuts[data.cuts.length - 2] : null;

  const groupTotal = (group: string) =>
    flow.filter((item) => item.group === group).reduce((sum, item) => sum + item.count, 0);
  const groups = [
    { key: "unprocessed", span: 5, label: t("operationalOverview.hourly.groupUnprocessed") },
    { key: "in_process", span: 2, label: t("operationalOverview.hourly.groupInProcess") },
    { key: "ready_to_ship", span: 1, label: t("operationalOverview.hourly.groupReadyToShip") },
    { key: "finished", span: 1, label: t("operationalOverview.hourly.groupFinished") },
  ];

  const totalOrders = flow.reduce((sum, item) => sum + item.count, 0);

  const mustShipClass = (status: string, count: number) => {
    if (status === "PACKED") return "text-cabina-pos";
    if (count > 0) return "text-cabina-neg";
    return "text-cabina-t2";
  };

  const avgLabel = (metric: string | null, status: string) => {
    if (metric === "waitingtime") return t("operationalOverview.hourly.avgWait");
    if (metric === "pickingtime") return t("operationalOverview.hourly.avgPicking");
    if (status === "PICKED") return t("operationalOverview.hourly.avgToPack");
    if (status === "PACKED") return t("operationalOverview.hourly.avgToShip");
    return "";
  };

  return (
    <div className={`${panelClass} px-4 pb-4 pt-3.5`}>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-x-7 gap-y-2">
          {[
            [t("operationalOverview.hourly.arrivedToday"), data.totals.arrivedToday],
            [t("operationalOverview.hourly.openOrders"), data.totals.openOrders],
          ].map(([label, value]) => (
            <div key={String(label)}>
              <div className="text-xs text-cabina-t2">{label}</div>
              <div className="text-xl font-semibold tabular-nums tracking-tight text-cabina-t1">
                {Number(value).toLocaleString()}
              </div>
            </div>
          ))}
        </div>
        <button
          type="button"
          aria-pressed={showPriority}
          onClick={() => setShowPriority((current) => !current)}
          className={`inline-flex items-center rounded-[6px] border border-cabina-b1 px-2.5 py-1 text-[12px] font-medium hover:border-cabina-t1 focus:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y focus-visible:ring-offset-2 ${
            showPriority ? "bg-cabina-t1 text-th-tx" : "bg-cabina-s1 text-cabina-t1"
          }`}
        >
          {t("operationalOverview.hourly.priorityByStatus")}
        </button>
      </div>
      <div className="overflow-x-auto">
        <div className="min-w-[1040px]">
          <div className="grid grid-cols-9">
            {groups.map((group) => (
              <div
                key={group.key}
                className={`flex gap-1 border-t-[3px] px-3 pt-1.5 ${
                  group.span === 1 ? "flex-col items-start" : "items-baseline justify-between"
                } ${GROUP_SURFACE[group.key]}`}
                style={{ gridColumn: `span ${group.span}`, borderTopColor: GROUP_BORDER[group.key] }}
              >
                <b className="text-[13px] leading-tight text-cabina-t1">{group.label}</b>
                <span className="text-xs tabular-nums text-cabina-t2">
                  {group.key === "finished"
                    ? data.totals.despatchedToday
                    : `${groupTotal(group.key)} ${t("operationalOverview.hourly.orders")}`}
                </span>
              </div>
            ))}
          </div>

          <ol className="grid grid-cols-9">
            {flow.map((item, index) => {
              const isBottleneck = item.status === bottleneckStatus && item.status !== "PACKED";
              const isDone = item.status === "DESPATCHED";
              const delta = item.previousCount == null ? null : item.count - item.previousCount;
              const color = isBottleneck ? HOURLY_COLORS.neg : isDone ? "var(--pos)" : HOURLY_COLORS.ink;
              const share = totalOrders > 0 ? Math.round((item.count / totalOrders) * 100) : 0;
              const breakdown = breakdownByStatus.get(item.status) ?? EMPTY_BREAKDOWN;
              const values = item.history.map((point) => point.count);
              return (
                <li
                  key={item.status}
                  className={`relative border-r border-dashed border-cabina-b1 px-3 py-2.5 last:border-r-0 ${
                    isBottleneck
                      ? "bg-cabina-neg/10 shadow-[inset_0_3px_0_var(--neg)]"
                      : GROUP_SURFACE[item.group] ?? ""
                  }`}
                >
                  <div className="flex h-[30px] items-start gap-1 text-[11.5px] font-semibold leading-tight text-cabina-t2">
                    <StatusGlyph status={item.status} className="mt-px h-3.5 w-3.5 shrink-0" />
                    <span>{t(`operationalOverview.statuses.${item.status}`)}</span>
                  </div>
                  <div
                    className="text-[30px] font-semibold leading-none tracking-tight tabular-nums"
                    style={{ color: isBottleneck ? HOURLY_COLORS.neg : HOURLY_COLORS.ink }}
                  >
                    {item.count.toLocaleString()}
                    {totalOrders > 0 ? (
                      <span className="ml-1.5 align-middle text-[13px] font-semibold text-cabina-t2">{share}%</span>
                    ) : null}
                  </div>
                  <div className="mt-1 text-[11.5px] font-semibold tabular-nums">
                    {isDone ? (
                      <span className="text-cabina-pos">
                        +{data.hours.find((row) => row.isCurrent)?.despatched ?? 0}{" "}
                        {t("operationalOverview.hourly.thisHour")}
                      </span>
                    ) : delta == null ? (
                      <span className="font-normal text-cabina-t2">
                        {t("operationalOverview.hourly.noPrevious")}
                      </span>
                    ) : delta === 0 ? (
                      <span className="text-cabina-t2">
                        = {fmt(t("operationalOverview.hourly.vsPrev"), { time: previousCut ?? "" })}
                      </span>
                    ) : (
                      <span className={delta > 0 ? "text-cabina-neg" : "text-cabina-pos"}>
                        {delta > 0 ? "▲" : "▼"} {Math.abs(delta)}{" "}
                        {fmt(t("operationalOverview.hourly.vsPrev"), { time: previousCut ?? "" })}
                      </span>
                    )}
                  </div>
                  {showPriority ? (
                    <ul className="mt-2 space-y-1">
                      {PRIORITY_ROWS.map((row) => (
                        <li
                          key={row.key}
                          className={`flex items-center justify-between rounded-[4px] px-1.5 py-0.5 text-[11px] font-semibold ${row.tone}`}
                        >
                          <span>{t(`operationalOverview.${row.labelKey}`)}</span>
                          <span className="tabular-nums">{breakdown[row.key].toLocaleString()}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <>
                      <div className="mt-2">
                        <Sparkline
                          values={values}
                          color={color}
                          ariaLabel={`${item.status}: ${item.history.map((p) => `${p.at} ${p.count}`).join(", ")}`}
                        />
                      </div>
                      <div className="mt-1 text-[11px] text-cabina-t2">
                        {isDone
                          ? t("operationalOverview.hourly.todayCumulative")
                          : item.avgHours != null
                            ? `${avgLabel(item.avgMetric, item.status)} ${formatHours(item.avgHours)}`
                            : " "}
                      </div>
                    </>
                  )}
                  <div
                    className={`mt-0.5 text-[11px] font-semibold tabular-nums ${mustShipClass(item.status, item.mustShipToday ?? 0)}`}
                  >
                    {(item.mustShipToday ?? 0).toLocaleString()} {t("operationalOverview.hourly.mustShipOnStatus")}
                  </div>
                  {index < flow.length - 1 ? (
                    <span
                      className="absolute -right-[9px] top-[50px] z-[1] grid h-[18px] w-[18px] place-items-center rounded-full border border-cabina-b1 bg-cabina-s1 text-cabina-t2"
                      aria-hidden
                    >
                      <ChevronRight className="h-3 w-3" strokeWidth={2} />
                    </span>
                  ) : null}
                </li>
              );
            })}
          </ol>
          {data.cuts.length < 2 ? (
            <p className="mt-1 text-[11.5px] text-cabina-t2">{t("operationalOverview.hourly.noHistory")}</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}
