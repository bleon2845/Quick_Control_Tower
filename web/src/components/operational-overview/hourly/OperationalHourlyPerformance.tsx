"use client";

import type { OperationalHourlyView } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { displayPickerName, fmt, formatHours, formatMinutes, HOURLY_COLORS, panelClass } from "./hourlyFormat";

type Props = { data: OperationalHourlyView };

function QueueLine({ points }: { points: { at: string; count: number }[] }) {
  if (points.length < 2) return <div className="h-16" aria-hidden />;
  const width = 300;
  const height = 64;
  const max = Math.max(...points.map((p) => p.count), 1);
  const coords = points.map((p, i) => [
    10 + (i * (width - 20)) / (points.length - 1),
    height - 16 - ((height - 26) * p.count) / max,
  ]);
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="block w-full" aria-hidden>
      <polyline points={coords.map((c) => c.join(",")).join(" ")} fill="none" stroke={HOURLY_COLORS.neg} strokeWidth={2.2} />
      {coords.map((c, i) => (
        <g key={points[i].at}>
          <circle cx={c[0]} cy={c[1]} r={2.4} fill={HOURLY_COLORS.neg} />
          {(i % 2 === 0 && i !== coords.length - 2) || i === coords.length - 1 ? (
            <text
              x={c[0]}
              y={height - 2}
              textAnchor={i === 0 ? "start" : i === coords.length - 1 ? "end" : "middle"}
              fontSize={10}
              fill={HOURLY_COLORS.ink3}
            >
              {points[i].at}
            </text>
          ) : null}
        </g>
      ))}
    </svg>
  );
}

export default function OperationalHourlyPerformance({ data }: Props) {
  const { t } = useTranslation();
  const bottleneck = data.bottleneck;
  const idle = data.pickers.filter((picker) => picker.state === "idle");
  const idleMin = data.idleThresholdMinutes;
  const status = (key: string) => t(`operationalOverview.statuses.${key}`);

  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <div className={`${panelClass} ${bottleneck ? "shadow-[inset_3px_0_0_#A8332B]" : ""}`}>
        <div className="px-4 pb-1 pt-3.5">
          <h4 className="text-xs font-semibold text-ledger-ink-2">{t("operationalOverview.hourly.bottleneckTitle")}</h4>
          {bottleneck ? (
            <>
              <div className="text-[28px] font-semibold leading-tight tracking-tight text-ledger-neg">
                {status(bottleneck.status)} → {status(bottleneck.nextStatus)}
              </div>
              <p className="mt-1 text-[12.5px] text-ledger-ink-2">
                {fmt(t("operationalOverview.hourly.bottleneckBody"), {
                  n: bottleneck.count,
                  status: status(bottleneck.status),
                  avg: formatHours(bottleneck.avgHours),
                })}{" "}
                {bottleneck.growthToday != null && bottleneck.sinceLabel
                  ? fmt(t("operationalOverview.hourly.bottleneckGrowth"), {
                      delta: `${bottleneck.growthToday > 0 ? "+" : ""}${bottleneck.growthToday}`,
                      time: bottleneck.sinceLabel,
                    })
                  : null}
              </p>
            </>
          ) : (
            <p className="mt-2 text-[12.5px] text-ledger-ink-3">{t("operationalOverview.hourly.noBottleneck")}</p>
          )}
        </div>
        {bottleneck && bottleneck.history.length >= 2 ? (
          <div className="px-4 pb-3 pt-2">
            <QueueLine points={bottleneck.history} />
            <div className="mt-1 text-[11.5px] text-ledger-ink-3">
              {fmt(t("operationalOverview.hourly.queueAtSync"), { status: status(bottleneck.status) })}
            </div>
          </div>
        ) : null}
      </div>

      <div className={panelClass}>
        <div className="px-4 pb-1 pt-3.5">
          <h4 className="text-xs font-semibold text-ledger-ink-2">{t("operationalOverview.hourly.idleTitle")}</h4>
          <div className="text-[28px] font-semibold leading-tight tracking-tight tabular-nums text-ledger-ink">
            {idle.length}{" "}
            <span className="text-[15px] font-medium tracking-normal text-ledger-ink-2">
              {fmt(t("operationalOverview.hourly.idleOf"), { n: data.pickers.length })}
            </span>
          </div>
          <p className="mt-1 text-[12.5px] text-ledger-ink-2">
            {fmt(t("operationalOverview.hourly.idleBody"), { min: idleMin })}
          </p>
        </div>
        <ul className="px-4 pb-3 pt-1">
          {idle.length === 0 ? (
            <li className="border-t border-ledger-rule-soft py-2 text-[12.5px] text-ledger-ink-3">
              {t("operationalOverview.hourly.noIdle")}
            </li>
          ) : (
            idle.slice(0, 5).map((picker) => (
              <li key={picker.user} className="flex items-center justify-between gap-2 border-t border-ledger-rule-soft py-1.5">
                <span className="min-w-0 text-[11px] leading-snug">
                  <b className="break-all text-ledger-ink">{displayPickerName(picker.user)}</b>{" "}
                  <span className="text-[11px] text-ledger-ink-3">
                    {picker.lastActivityAt ? fmt(t("operationalOverview.hourly.lastFinish"), { time: picker.lastActivityAt }) : ""} ·{" "}
                    {picker.ordersToday} {t("operationalOverview.hourly.today")}
                  </span>
                </span>
                <span className="shrink-0 rounded bg-ledger-neg-bg px-1.5 py-0.5 text-[11px] font-semibold text-ledger-neg">
                  {t("operationalOverview.hourly.idle")} {formatMinutes(picker.idleMinutes)}
                </span>
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  );
}

export function OperationalHourlyPickers({
  data,
  avgPickingLabel,
}: Props & { avgPickingLabel: string | null }) {
  const { t } = useTranslation();
  return (
    <div className={`${panelClass} mt-3`}>
      <div className="flex flex-wrap items-baseline justify-between gap-3 px-4 pt-3">
        <div>
          <h3 className="font-serif text-lg font-normal text-ledger-ink">{t("operationalOverview.hourly.pickersTitle")}</h3>
          {avgPickingLabel ? (
            <p className="mt-0.5 text-[11px] font-semibold uppercase tracking-wider text-ledger-ink-2">
              {t("operationalOverview.avgPickingPerOrderTitle")}{" "}
              <span className="text-sm font-semibold normal-case tracking-normal text-ledger-ink">{avgPickingLabel}</span>
            </p>
          ) : null}
        </div>
        <small className="text-xs text-ledger-ink-3">
          {fmt(t("operationalOverview.hourly.pickersHint"), { min: data.idleThresholdMinutes })}
        </small>
      </div>
      {data.pickers.length === 0 ? (
        <p className="px-4 pb-4 pt-3 text-[12.5px] text-ledger-ink-3">{t("operationalOverview.hourly.noPickers")}</p>
      ) : (
        <ul className="grid gap-2 px-4 pb-3.5 pt-3 [grid-template-columns:repeat(auto-fit,minmax(11rem,1fr))]">
          {data.pickers.map((picker, index) => {
            const idle = picker.state === "idle";
            const rank = picker.rank ?? index + 1;
            return (
              <li
                key={picker.user}
                className={`relative min-w-0 rounded-[8px] border p-2.5 ${
                  idle ? "border-ledger-neg bg-[#FFF4F1]" : "border-ledger-rule bg-ledger-surface"
                }`}
              >
                <span className="absolute right-2.5 top-2.5 text-[11px] font-semibold tabular-nums text-ledger-ink-3">
                  #{rank}
                </span>
                {picker.state === "active" ? (
                  <span className="absolute right-9 top-3 h-2 w-2 rounded-full bg-ledger-pos" aria-hidden />
                ) : null}
                <div className="truncate pr-10 text-sm font-semibold leading-snug text-ledger-ink" title={displayPickerName(picker.user)}>
                  {displayPickerName(picker.user)}
                </div>
                <div className="truncate text-[11.5px] text-ledger-ink-2">
                  {picker.state === "active"
                    ? `${picker.currentOrder ?? ""} · ${formatMinutes(picker.currentMinutes)}`
                    : picker.lastActivityAt
                      ? fmt(t("operationalOverview.hourly.lastFinish"), { time: picker.lastActivityAt })
                      : "—"}
                </div>
                <div
                  className={`mt-2 whitespace-nowrap text-xl font-semibold tabular-nums tracking-tight ${
                    idle ? "text-ledger-neg" : "text-ledger-ink"
                  }`}
                >
                  {idle ? (
                    formatMinutes(picker.idleMinutes)
                  ) : (
                    <>
                      {picker.ordersToday}{" "}
                      <span className="text-xs font-medium text-ledger-ink-3">{t("operationalOverview.hourly.today")}</span>
                    </>
                  )}
                </div>
                <div className="truncate text-[11.5px] text-ledger-ink-3">
                  {picker.state === "active"
                    ? t("operationalOverview.hourly.pickingNow")
                    : picker.state === "recent"
                      ? t("operationalOverview.hourly.between")
                      : `${t("operationalOverview.hourly.idle")} · ${picker.ordersToday} ${t("operationalOverview.hourly.today")}`}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
