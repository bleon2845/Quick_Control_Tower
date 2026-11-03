"use client";

import { useMemo, useState } from "react";
import { ChevronRight } from "lucide-react";
import type {
  OperationalHourlyView,
  OperationalOverviewPriorityBreakdown,
  OperationalOverviewSection,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { fmt, formatHours, HOURLY_COLORS, OPEN_STAGE_COLORS, panelClass, Sparkline } from "./hourlyFormat";

type Props = { data: OperationalHourlyView; sections: OperationalOverviewSection[] };

const EMPTY_BREAKDOWN: OperationalOverviewPriorityBreakdown = {
  priorityUrgent: 0,
  priority1: 0,
  priority2: 0,
  priority3: 0,
};

const PRIORITY_ROWS: { key: keyof OperationalOverviewPriorityBreakdown; labelKey: string; tone: string }[] = [
  { key: "priorityUrgent", labelKey: "priorityShortUrgent", tone: "bg-ledger-neg-bg text-ledger-neg" },
  { key: "priority1", labelKey: "priorityShortOne", tone: "bg-ledger-neg-bg text-ledger-neg" },
  { key: "priority2", labelKey: "priorityShortTwo", tone: "bg-ledger-mid-bg text-ledger-mid" },
  { key: "priority3", labelKey: "priorityShortThree", tone: "bg-ledger-pos-bg text-ledger-pos" },
];

const GROUP_BORDER: Record<string, string> = {
  unprocessed: HOURLY_COLORS.ink,
  in_process: "#C98A5A",
  finished: "#1F6F4A",
};

const GROUP_SURFACE: Record<string, string> = {
  unprocessed: "bg-[#F3F1EC]",
  in_process: "bg-[#FBF6D8]",
  finished: "bg-[#E6F0E8]",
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
    { key: "unprocessed", label: t("operationalOverview.hourly.groupUnprocessed"), span: 5 },
    { key: "in_process", label: t("operationalOverview.hourly.groupInProcess"), span: 3 },
    { key: "finished", label: t("operationalOverview.hourly.groupFinished"), span: 1 },
  ];

  const totalOrders = flow.reduce((sum, item) => sum + item.count, 0);

  const avgLabel = (metric: string | null, status: string) => {
    if (metric === "waitingtime") return t("operationalOverview.hourly.avgWait");
    if (metric === "pickingtime") return t("operationalOverview.hourly.avgPicking");
    if (status === "PICKED") return t("operationalOverview.hourly.avgToPack");
    if (status === "PACKED") return t("operationalOverview.hourly.avgToShip");
    return "";
  };

  const count = (status: string) => flow.find((item) => item.status === status)?.count ?? 0;
  const unprocessed = groupTotal("unprocessed");
  const open = Math.max(data.totals.openOrders, 1);
  const openBar = [
    { label: t("operationalOverview.hourly.groupUnprocessed"), value: unprocessed, color: OPEN_STAGE_COLORS.unprocessed },
    { label: t("operationalOverview.hourly.picking"), value: count("PICKINGSTARTED"), color: OPEN_STAGE_COLORS.picking },
    { label: t("operationalOverview.statuses.PICKED"), value: count("PICKED"), color: OPEN_STAGE_COLORS.picked },
    { label: t("operationalOverview.statuses.PACKED"), value: count("PACKED"), color: OPEN_STAGE_COLORS.packed },
  ];
  const openMajority = openBar.reduce((best, part) => (part.value > best.value ? part : best), openBar[0]);

  return (
    <div className={`${panelClass} px-4 pb-4 pt-3.5`}>
      <div className="mb-2.5 flex justify-end">
        <button
          type="button"
          aria-pressed={showPriority}
          onClick={() => setShowPriority((current) => !current)}
          className={`inline-flex items-center rounded-[6px] border border-ledger-rule px-2.5 py-1 text-[12px] font-medium hover:border-ledger-ink ${
            showPriority ? "bg-ledger-ink" : "bg-ledger-surface text-ledger-ink"
          }`}
          style={showPriority ? { color: "#FFFFFF" } : undefined}
        >
          {t("operationalOverview.hourly.priorityByStatus")}
        </button>
      </div>
      <div className="overflow-x-auto">
        <div className="min-w-[1040px]">
          <div className="mb-2.5 grid gap-3.5" style={{ gridTemplateColumns: "5fr 3fr 1fr" }}>
            {groups.map((group) => (
              <div
                key={group.key}
                className={`flex items-baseline justify-between rounded-t-[6px] border-t-[3px] px-2 pt-1.5 ${GROUP_SURFACE[group.key]}`}
                style={{ borderTopColor: GROUP_BORDER[group.key] }}
              >
                <b className="text-[13px] text-ledger-ink">{group.label}</b>
                <span className="text-xs tabular-nums text-ledger-ink-2">
                  {group.key === "finished"
                    ? data.totals.despatchedToday
                    : `${groupTotal(group.key)} ${t("operationalOverview.hourly.orders")}`}
                </span>
              </div>
            ))}
          </div>

          <ol className="grid grid-cols-9">
            {flow.map((item, index) => {
              const isBottleneck = item.status === bottleneckStatus;
              const isDone = item.status === "DESPATCHED";
              const delta = item.previousCount == null ? null : item.count - item.previousCount;
              const color = isBottleneck ? HOURLY_COLORS.neg : isDone ? "#1F6F4A" : HOURLY_COLORS.ink;
              const share = totalOrders > 0 ? Math.round((item.count / totalOrders) * 100) : 0;
              const breakdown = breakdownByStatus.get(item.status) ?? EMPTY_BREAKDOWN;
              const values = item.history.map((point) => point.count);
              return (
                <li
                  key={item.status}
                  className={`relative border-r border-dashed border-ledger-rule-soft px-3 py-2.5 last:border-r-0 ${
                    isBottleneck
                      ? "bg-[#FFF4F1] shadow-[inset_0_3px_0_#A8332B]"
                      : GROUP_SURFACE[item.group] ?? ""
                  }`}
                >
                  <div className="h-[30px] text-[11.5px] font-semibold leading-tight text-ledger-ink-2">
                    {t(`operationalOverview.statuses.${item.status}`)}
                  </div>
                  <div
                    className="text-[30px] font-semibold leading-none tracking-tight tabular-nums"
                    style={{ color: isBottleneck ? HOURLY_COLORS.neg : HOURLY_COLORS.ink }}
                  >
                    {item.count.toLocaleString()}
                    {totalOrders > 0 ? (
                      <span className="ml-1.5 align-middle text-[13px] font-semibold text-ledger-ink-3">{share}%</span>
                    ) : null}
                  </div>
                  <div className="mt-1 text-[11.5px] font-semibold tabular-nums">
                    {isDone ? (
                      <span className="text-ledger-pos">
                        +{data.hours.find((row) => row.isCurrent)?.despatched ?? 0}{" "}
                        {t("operationalOverview.hourly.thisHour")}
                      </span>
                    ) : delta == null ? (
                      <span className="font-normal text-ledger-ink-3">
                        {t("operationalOverview.hourly.noPrevious")}
                      </span>
                    ) : delta === 0 ? (
                      <span className="text-ledger-ink-3">
                        = {fmt(t("operationalOverview.hourly.vsPrev"), { time: previousCut ?? "" })}
                      </span>
                    ) : (
                      <span className={delta > 0 ? "text-ledger-neg" : "text-ledger-pos"}>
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
                      <div className="mt-1 text-[11px] text-ledger-ink-3">
                        {isDone
                          ? t("operationalOverview.hourly.todayCumulative")
                          : item.avgHours != null
                            ? `${avgLabel(item.avgMetric, item.status)} ${formatHours(item.avgHours)}`
                            : " "}
                      </div>
                    </>
                  )}
                  {index < flow.length - 1 ? (
                    <span
                      className="absolute -right-[9px] top-[50px] z-[1] grid h-[18px] w-[18px] place-items-center rounded-full border border-ledger-rule bg-ledger-surface text-ledger-ink-3"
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
            <p className="mt-1 text-[11.5px] text-ledger-ink-3">{t("operationalOverview.hourly.noHistory")}</p>
          ) : null}
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-7 gap-y-3 border-t border-ledger-rule-soft pt-3">
        {[
          [t("operationalOverview.hourly.arrivedToday"), data.totals.arrivedToday],
          [t("operationalOverview.hourly.openOrders"), data.totals.openOrders],
          [t("operationalOverview.hourly.despatchedToday"), data.totals.despatchedToday],
        ].map(([label, value]) => (
          <div key={String(label)}>
            <div className="text-xs text-ledger-ink-2">{label}</div>
            <div className="text-xl font-semibold tabular-nums tracking-tight text-ledger-ink">
              {Number(value).toLocaleString()}
            </div>
          </div>
        ))}
        <div className="min-w-[260px] flex-1">
          <div className="mb-1.5 text-xs text-ledger-ink-2">{t("operationalOverview.hourly.whereOpenNow")}</div>
          <div className="flex h-4 overflow-hidden rounded-full bg-ledger-neutral-bg">
            {openBar.map((part) =>
              part.value > 0 ? (
                <i
                  key={part.label}
                  className="block min-w-2"
                  style={{ width: `${(part.value / open) * 100}%`, background: part.color }}
                  title={`${part.label} ${part.value}`}
                />
              ) : null,
            )}
          </div>
          <div className="mt-1.5 flex flex-wrap gap-x-3 text-[11.5px] text-ledger-ink-3">
            {openBar.map((part) => {
              const share = Math.round((part.value / open) * 100);
              const isMajority = part.label === openMajority.label && part.value > 0;
              return (
                <span
                  key={part.label}
                  className={`inline-flex items-center gap-1.5 ${isMajority ? "font-semibold text-ledger-ink" : ""}`}
                >
                  <span className="h-2.5 w-2.5 rounded-[2px]" style={{ background: part.color }} />
                  {part.label} {part.value}
                  {part.value > 0 ? ` · ${share}%` : ""}
                </span>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
