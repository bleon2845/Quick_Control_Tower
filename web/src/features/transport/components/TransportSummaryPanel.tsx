"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  transportRevenueGpOption,
  type TransportRevenueMetric,
} from "@/features/transport/charts/options";
import TransportSummaryMethodologyNotice from "@/features/transport/components/TransportSummaryMethodologyNotice";
import { TransportChartPanel } from "@/features/transport/components/TransportChart";
import { apiGetBrokerageSummaryPanel } from "@/lib/api";
import { formatNumber } from "@/lib/kpiFormat";
import { useTranslation } from "@/i18n/LanguageProvider";
import type {
  BrokerageFilterState,
  TransportSummaryLine,
  TransportSummaryLineRow,
  TransportSummaryPanel as SummaryData,
  TransportSummaryStageCard,
  TransportSummaryTopRow,
} from "@/types/brokerage";

/** Line identity colors (same order everywhere on the page). */
const LINE_COLOR: Record<TransportSummaryLine, string> = {
  LTL: "#1C1B19",
  FTL: "#B8860B",
  DEDICATED: "#3B6EA8",
  TRANSFER: "#C98A5A",
  DRAYAGE: "#6E8B3D",
};
const LINE_LABEL: Record<TransportSummaryLine, string> = {
  LTL: "LTL",
  FTL: "FTL",
  DEDICATED: "Dedicated",
  TRANSFER: "Transfer",
  DRAYAGE: "Drayage",
};
const POS = "#1F6F4A";
const NEG = "#A8332B";
const YELLOW = "#FDD402";

type MomMetric = "revenue" | "gp" | "services";
type TopsLineFilter = "ALL" | TransportSummaryLine;

// ------------------------------------------------------------- formatters

function usd(value: number | null | undefined): string {
  if (value == null) return "—";
  return `$${formatNumber(value)}`;
}

function usdShort(value: number | null | undefined): string {
  if (value == null) return "—";
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `$${(value / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `$${Math.round(value / 1_000)}K`;
  return `$${Math.round(value)}`;
}

function pct(value: number | null | undefined, digits = 1): string {
  if (value == null) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

function variationClass(status: "positive" | "negative" | "neutral" | null | undefined): string {
  if (status === "positive") return "fin-pos";
  if (status === "negative") return "fin-neg";
  if (status === "neutral") return "fin-neutral";
  return "";
}

function Growth({
  value,
  status,
  label,
  points = false,
}: {
  value: number | null;
  status?: "positive" | "negative" | "neutral" | null;
  label?: string;
  points?: boolean;
}) {
  if (value == null) return <span className="text-cabina-t3">—{label ? ` ${label}` : ""}</span>;
  const amount = points ? `${Math.abs(value * 100).toFixed(1)} pp` : `${Math.abs(value * 100).toFixed(1)}%`;
  const mark = status === "positive" ? "▲" : status === "negative" ? "▼" : "";
  return (
    <span className="whitespace-nowrap">
      <span className={`font-semibold ${variationClass(status)}`}>
        {mark ? `${mark} ` : ""}
        {amount}
      </span>
      {label ? <span className="text-cabina-t3"> {label}</span> : null}
    </span>
  );
}

function LineDot({ line }: { line: TransportSummaryLine }) {
  return (
    <span
      aria-hidden
      className="mr-1.5 inline-block h-2 w-2 shrink-0 rounded-[2px] align-[-1px]"
      style={{ background: LINE_COLOR[line] }}
    />
  );
}

function Section({
  title,
  extra,
  children,
}: {
  title: string;
  extra?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="mt-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 flex-1 items-center gap-2">
          <span className="h-[18px] w-1 shrink-0 rounded-sm bg-cabina-y" aria-hidden />
          <h2 className="shrink-0 text-[17px] font-semibold tracking-[-0.015em] text-cabina-t1">{title}</h2>
          <span className="h-px min-w-4 flex-1 bg-cabina-b2" aria-hidden />
        </div>
        {extra ? <div className="shrink-0">{extra}</div> : null}
      </div>
      {children}
    </section>
  );
}

function Toggle<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: Array<{ id: T; label: string }>;
  onChange: (next: T) => void;
}) {
  return (
    <div className="inline-flex overflow-hidden rounded-[6px] border border-cabina-b1" role="group">
      {options.map((option) => {
        const active = option.id === value;
        return (
          <button
            key={option.id}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.id)}
            className={`px-3.5 py-1.5 text-[12px] font-semibold transition ${
              active ? "bg-scrim" : "bg-cabina-s1 text-cabina-t2 hover:text-cabina-t1"
            }`}
            style={active ? { color: YELLOW } : undefined}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------- blocks

function SyncDelta({ newCount, delta }: { newCount: number; delta: number }) {
  const { t } = useTranslation();
  const label = fill(t("brokerage.summaryPanel.newSinceSync"), { n: formatNumber(newCount) });
  if (delta > 0) {
    return (
      <span className="whitespace-nowrap">
        <span className="font-semibold" style={{ color: POS }}>
          ▲ {label}
        </span>
      </span>
    );
  }
  if (delta < 0) {
    return (
      <span className="whitespace-nowrap">
        <span className="font-semibold" style={{ color: NEG }}>
          ▼ {label}
        </span>
      </span>
    );
  }
  return (
    <span className="whitespace-nowrap">
      <span className="font-semibold" style={{ color: "#B8860B" }}>
        = {label}
      </span>
    </span>
  );
}

function OverallCards({ data }: { data: SummaryData }) {
  const { t } = useTranslation();
  const { overall } = data;
  const vsPrior = t("brokerage.summaryPanel.vsPriorMonth");
  const yearAvg = overall.yearAvg;
  const cards: Array<{ title: string; value: string; sub: string; growth: ReactNode }> = [
    {
      title: t("brokerage.summaryPanel.invoiced"),
      value: usdShort(overall.month.invoiced),
      sub: fill(t("brokerage.summaryPanel.monthlyAvg"), { value: usdShort(yearAvg.invoiced) }),
      growth: <Growth value={overall.growth.invoiced} status={overall.growthStatus?.invoiced} label={vsPrior} />,
    },
    {
      title: t("brokerage.summaryPanel.services"),
      value: formatNumber(overall.month.services),
      sub: fill(t("brokerage.summaryPanel.monthlyAvg"), { value: formatNumber(Math.round(yearAvg.services)) }),
      growth: <Growth value={overall.growth.services} status={overall.growthStatus?.services} label={vsPrior} />,
    },
    {
      title: t("brokerage.summaryPanel.avgAmount"),
      value: usd(overall.month.avgAmount),
      sub: fill(t("brokerage.summaryPanel.monthlyAvg"), { value: usd(yearAvg.avgAmount) }),
      growth: <Growth value={overall.growth.avgAmount} status={overall.growthStatus?.avgAmount} label={vsPrior} />,
    },
    {
      title: t("brokerage.summaryPanel.gpPct"),
      value: pct(overall.month.gpPct),
      sub: fill(t("brokerage.summaryPanel.monthlyAvg"), { value: pct(yearAvg.gpPct) }),
      growth: <Growth value={overall.growth.gpPp} status={overall.growthStatus?.gpPp} label={vsPrior} points />,
    },
    {
      title: t("brokerage.summaryPanel.openPipeline"),
      value: usdShort(overall.openPipeline),
      sub: fill(t("brokerage.summaryPanel.servicesNotInvoiced"), { n: formatNumber(overall.openServices) }),
      growth: <SyncDelta newCount={overall.newSinceSync} delta={overall.pipelineDeltaSinceSync} />,
    },
  ];
  return (
    <div className="overflow-x-auto">
      <div className="grid w-max min-w-full gap-2.5" style={{ gridAutoFlow: "column", gridAutoColumns: "minmax(12rem, 1fr)" }}>
      {cards.map((card, index) => (
        <article
          key={card.title}
          className="min-w-0 rounded-[8px] border border-cabina-b1 bg-cabina-s1 px-3.5 py-3"
          style={{ boxShadow: `inset 0 3px 0 ${index === 0 ? POS : "#1C1B19"}` }}
        >
          <p className="text-[11.5px] text-cabina-t2">{card.title}</p>
          <p className="mt-0.5 text-[25px] font-semibold leading-tight tabular-nums text-cabina-t1">{card.value}</p>
          <p className="mt-1 truncate text-[11.5px] tabular-nums text-cabina-t2">{card.sub}</p>
          <p className="mt-0.5 text-[11.5px] tabular-nums">{card.growth}</p>
        </article>
      ))}
      </div>
    </div>
  );
}

function stageNote(note: TransportSummaryStageCard["stages"][number]["note"], t: (k: string) => string): string | null {
  if (!note) return null;
  const n = formatNumber(note.value);
  if (note.kind === "oldestDays") return fill(t("brokerage.summaryPanel.noteOldest"), { n });
  if (note.kind === "newSinceSync") return fill(t("brokerage.summaryPanel.noteNewSinceSync"), { n });
  if (note.kind === "avgDays") return fill(t("brokerage.summaryPanel.noteAvgDays"), { n: note.value.toFixed(1) });
  return fill(t("brokerage.summaryPanel.noteToBeInvoiced"), { n });
}

/** First stage grey, in-between stages yellow, invoiced green, canceled grey. */
function stageBarColor(stage: string): string {
  if (stage === "transit" || stage === "delivered") return YELLOW;
  if (stage === "invoiced") return POS;
  return "#8D887D";
}

function StageCards({ cards }: { cards: TransportSummaryStageCard[] }) {
  const { t } = useTranslation();
  return (
    <div className="overflow-x-auto">
      <div className="grid w-max min-w-full items-stretch gap-2.5" style={{ gridAutoFlow: "column", gridAutoColumns: "minmax(14rem, 1fr)" }}>
      {cards.map((card) => {
        const max = Math.max(1, ...card.stages.map((s) => s.count));
        return (
          <article
            key={card.line}
            className="flex min-h-0 min-w-0 flex-col rounded-[8px] border border-cabina-b1 bg-cabina-s1 px-3.5 py-3"
          >
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-[14.5px] font-semibold text-cabina-t1">
                <LineDot line={card.line} />
                {LINE_LABEL[card.line]}
              </span>
              <span className="text-[11px] text-cabina-t3">{card.source}</span>
            </div>
            <p className="mt-1 text-[22px] font-semibold tabular-nums text-cabina-t1">
              {usdShort(card.openAmount)}
              <span className="ml-1 text-[11.5px] font-normal text-cabina-t3">
                {fill(t("brokerage.summaryPanel.openServices"), { n: formatNumber(card.openCount) })}
              </span>
            </p>
            <ul className="mt-1 flex flex-1 flex-col justify-evenly">
              {card.stages.map((stage) => {
                const note = stageNote(stage.note, t);
                return (
                  <li key={stage.stage} className="grid grid-cols-[1fr_32px_48px] items-center gap-x-2 py-1 text-[12px]">
                    <span className="min-w-0 text-cabina-t2">
                      {stage.label}
                      {note ? <span className="block text-[10.5px] text-cabina-t3">{note}</span> : null}
                    </span>
                    <b className="text-right tabular-nums text-cabina-t1">{formatNumber(stage.count)}</b>
                    <span className="text-right text-[11px] tabular-nums text-cabina-t3">{usdShort(stage.amount)}</span>
                    <span className="col-span-3 mt-1 h-1 rounded-sm bg-series-neutral-bg">
                      <span
                        className="block h-full rounded-sm"
                        style={{ width: `${(stage.count / max) * 100}%`, background: stageBarColor(stage.stage) }}
                      />
                    </span>
                  </li>
                );
              })}
            </ul>
          </article>
        );
      })}
      </div>
    </div>
  );
}

function DailySpark({ row, color }: { row: TransportSummaryLineRow; color: string }) {
  const w = 72;
  const h = 16;
  const { current, previous } = row.daily;
  const days = Math.max(previous.length, current.length, 2);
  const max = Math.max(1, ...current, ...previous) * 1.05;
  const x = (i: number) => 1 + (i / (days - 1)) * (w - 2);
  const y = (v: number) => h - 1 - (v / max) * (h - 2);
  const path = (values: number[]) => values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const last = current.length - 1;
  return (
    <svg width={w} height={h} aria-hidden className="shrink-0">
      {previous.length > 1 ? (
        <polyline points={path(previous)} fill="none" stroke="#BDB8AC" strokeWidth={1} strokeDasharray="2 2" />
      ) : null}
      {current.length > 1 ? <polyline points={path(current)} fill="none" stroke={color} strokeWidth={1.4} /> : null}
      {last >= 0 ? <circle cx={x(last)} cy={y(current[last])} r={1.6} fill={color} /> : null}
    </svg>
  );
}

function shareTone(share: number): "fin-pos" | "fin-neutral" | "fin-neg" {
  if (share >= 0.25) return "fin-pos";
  if (share >= 0.1) return "fin-neutral";
  return "fin-neg";
}

function LinesTable({ data }: { data: SummaryData }) {
  const { t } = useTranslation();
  const { rows, total } = data.lines;
  const monthName = data.period.monthLabel.split(" ")[0];
  const prevName = data.period.previousMonthLabel.split(" ")[0];
  const dailyTitle = data.period.isCurrentMonth
    ? fill(t("brokerage.summaryPanel.dailySoFar"), { day: data.period.dayCutoff })
    : t("brokerage.summaryPanel.dailyFull");
  const headers = [
    t("brokerage.summaryPanel.serviceLine"),
    t("brokerage.summaryPanel.invoiced"),
    t("brokerage.summaryPanel.share"),
    t("brokerage.summaryPanel.services"),
    t("brokerage.summaryPanel.avgMonthly"),
    t("brokerage.summaryPanel.avgAmount"),
    "GP $",
    "GP %",
    fill(t("brokerage.summaryPanel.vsPrevious"), { month: monthName, previous: prevName }),
    dailyTitle,
  ];
  const colWidths = ["11%", "9%", "7%", "8%", "9%", "9%", "9%", "7%", "11%", "20%"];
  return (
    <div className="fin-table-wrap mb-2 rounded-lg border border-cabina-b1">
      <table className="fin-table fin-table-compliance fin-table-transport">
        <colgroup>
          {headers.map((col, i) => (
            <col key={col} style={{ width: colWidths[i] }} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {headers.map((col) => (
              <th key={col} title={col}>
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.line}>
              <td className="fin-left text-center">
                <LineDot line={row.line} />
                {LINE_LABEL[row.line]}
              </td>
              <td className="text-center tabular-nums">{usd(row.invoiced)}</td>
              <td className={`text-center tabular-nums ${shareTone(row.share)}`}>{pct(row.share, 0)}</td>
              <td className="text-center tabular-nums">{formatNumber(row.services)}</td>
              <td className="text-center tabular-nums">{usd(row.avgMonthly)}</td>
              <td className="text-center tabular-nums">{usd(row.avgAmount)}</td>
              <td className="text-center tabular-nums">{row.hasCost ? usd(row.gpUsd) : "—"}</td>
              <td className={`text-center tabular-nums ${row.hasCost ? (row.gpPct != null && row.gpPct >= 0.15 ? "fin-pos" : "fin-neg") : "fin-neutral"}`}>
                {row.hasCost ? pct(row.gpPct) : t("brokerage.summaryPanel.noCostYet")}
              </td>
              <td className={`text-center tabular-nums ${variationClass(row.monthGrowthStatus)}`}>
                <Growth value={row.monthGrowth} status={row.monthGrowthStatus} />
              </td>
              <td className="fin-daily text-center tabular-nums">
                <span className="fin-daily-inner">
                  <DailySpark row={row} color={LINE_COLOR[row.line]} />
                  <span className="min-w-0 shrink truncate text-left">
                    <span className="block font-semibold leading-tight">{usdShort(row.daily.total)}</span>
                    <span className={`block text-[10px] leading-tight ${variationClass(row.daily.paceStatus)}`}>
                      <Growth value={row.daily.pace} status={row.daily.paceStatus} />
                    </span>
                  </span>
                </span>
              </td>
            </tr>
          ))}
          <tr className="fin-total-row">
            <td className="fin-left text-center">{t("brokerage.summaryPanel.allLines")}</td>
            <td className="text-center tabular-nums">{usd(total.invoiced)}</td>
            <td className="text-center tabular-nums">100%</td>
            <td className="text-center tabular-nums">{formatNumber(total.services)}</td>
            <td className="text-center tabular-nums">{usd(total.avgMonthly)}</td>
            <td className="text-center tabular-nums">{usd(total.avgAmount)}</td>
            <td className="text-center tabular-nums">{usd(total.gpUsd)}</td>
            <td className="text-center tabular-nums">{pct(total.gpPct)}*</td>
            <td className={`text-center tabular-nums ${variationClass(total.monthGrowthStatus)}`}>
              <Growth value={total.monthGrowth} status={total.monthGrowthStatus} />
            </td>
            <td className="fin-daily text-center tabular-nums">
              <span className="fin-daily-inner">
                <span className="font-semibold">{usdShort(total.dailyTotal)}</span>
                <span className={variationClass(total.dailyPaceStatus)}>
                  <Growth value={total.dailyPace} status={total.dailyPaceStatus} />
                </span>
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <p className="px-3 py-2 text-[11px] text-cabina-t3">
        {fill(t("brokerage.summaryPanel.linesFootnote"), { month: monthName, previous: prevName, day: data.period.dayCutoff })}
      </p>
      <p className="px-3 pb-2 text-[11px] text-cabina-t3">{t("brokerage.summaryPanel.linesSources")}</p>
    </div>
  );
}

function TopCard({
  title,
  subtitle,
  rows,
  byCount = false,
  note,
}: {
  title: string;
  subtitle: string;
  rows: TransportSummaryTopRow[];
  byCount?: boolean;
  note?: string;
}) {
  const { t } = useTranslation();
  const metric = (row: TransportSummaryTopRow) => (byCount ? row.services : row.invoiced);
  const max = Math.max(1, ...rows.map(metric));
  return (
    <article className="min-w-0 rounded-[8px] border border-cabina-b1 bg-cabina-s1">
      <div className="flex items-baseline justify-between gap-2 px-4 pt-3">
        <h3 className="text-[14px] font-semibold text-cabina-t1">{title}</h3>
        <small className="text-[11.5px] text-cabina-t3">{subtitle}</small>
      </div>
      <div className="px-4 pb-3 pt-1.5">
        {rows.length === 0 ? (
          <p className="py-3 text-[12px] text-cabina-t3">{t("brokerage.summaryPanel.noData")}</p>
        ) : (
          rows.map((row, index) => (
            <div
              key={row.name}
              className="grid grid-cols-[16px_minmax(0,1fr)_auto_46px] items-center gap-2 border-b border-cabina-b1 py-1.5 text-[12.5px] last:border-b-0"
            >
              <span className="text-[11px] text-cabina-t3">{index + 1}</span>
              <span className="relative min-w-0 truncate pb-1.5 text-cabina-t1" title={row.name}>
                {row.name}
                <span
                  aria-hidden
                  className="absolute bottom-0 left-0 h-[2px] rounded"
                  style={{ width: `${(metric(row) / max) * 100}%`, background: index === 0 ? YELLOW : "#E3DED3" }}
                />
              </span>
              <span className="text-right font-semibold tabular-nums text-cabina-t1">
                {byCount ? formatNumber(row.services) : usdShort(row.invoiced)}
              </span>
              <span
                className="text-right text-[11.5px] tabular-nums"
                style={{ color: row.gpPct == null ? "#8D887D" : row.gpPct >= 0.15 ? POS : NEG }}
              >
                {pct(row.gpPct)}
              </span>
            </div>
          ))
        )}
        {note ? <p className="mt-1.5 text-[11px] text-cabina-t3">{note}</p> : null}
      </div>
    </article>
  );
}

function MonthOverMonth({ data, metric }: { data: SummaryData; metric: MomMetric }) {
  const { t } = useTranslation();
  const { labels, lines } = data.monthOverMonth;
  const lineKeys = Object.keys(lines) as TransportSummaryLine[];
  const valueOf = (line: TransportSummaryLine, i: number): number | null => {
    const series = lines[line];
    if (metric === "revenue") return series.revenue[i];
    if (metric === "services") return series.services[i];
    return series.gp[i];
  };
  const fmt = (v: number | null) => (v == null ? "—" : metric === "services" ? formatNumber(v) : usdShort(v));
  const totals = data.monthOverMonth.totals?.[metric] ?? labels.map(() => null);
  const totalVariations = data.monthOverMonth.variations?.[metric];
  const totalStatuses = data.monthOverMonth.variationStatus?.[metric];
  const headers = [t("brokerage.summaryPanel.line"), ...labels.map((label) => label.split(" ")[0])];
  return (
    <div className="fin-table-wrap mb-2 rounded-lg border border-cabina-b1">
      <table className="fin-table fin-table-compliance fin-table-transport">
        <colgroup>
          <col style={{ width: "12%" }} />
          {labels.map((label) => (
            <col key={label} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {headers.map((col) => (
              <th key={col} title={col}>
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lineKeys.map((line) => {
            const noCost = metric === "gp" && data.lines.rows.find((r) => r.line === line)?.hasCost === false;
            return (
              <tr key={line}>
                <td className="fin-left text-center">
                  <LineDot line={line} />
                  {LINE_LABEL[line]}
                </td>
                {noCost ? (
                  <td
                    colSpan={labels.length}
                    className="text-center italic text-cabina-t3"
                    style={{ background: "repeating-linear-gradient(135deg,#FBFAF7 0 8px,#F4F1EA 8px 16px)" }}
                  >
                    {fill(t("brokerage.summaryPanel.momNoCost"), { line: LINE_LABEL[line] })}
                  </td>
                ) : (
                  labels.map((label, i) => {
                    const v = valueOf(line, i);
                    const variations = data.monthOverMonth.lineVariations?.[line]?.[metric];
                    const statuses = data.monthOverMonth.lineVariationStatus?.[line]?.[metric];
                    const g = variations?.[i] ?? null;
                    return (
                      <td key={label} className={`text-center tabular-nums leading-tight ${variationClass(statuses?.[i])}`}>
                        <span className="block">{fmt(v)}</span>
                        {variations ? (
                          <span className="block text-[9px] font-normal leading-tight">
                            <Growth value={g} status={statuses?.[i]} />
                          </span>
                        ) : null}
                      </td>
                    );
                  })
                )}
              </tr>
            );
          })}
          <tr className="fin-total-row">
            <td className="fin-left text-center">{t("brokerage.summaryPanel.allLines")}</td>
            {totals.map((v, i) => (
              <td
                key={labels[i]}
                className={`text-center tabular-nums leading-tight ${variationClass(totalStatuses?.[i])}`}
              >
                <span className="block">{fmt(v)}</span>
                {totalVariations ? (
                  <span className="block text-[9px] font-normal leading-tight">
                    <Growth value={totalVariations[i] ?? null} status={totalStatuses?.[i]} />
                  </span>
                ) : null}
              </td>
            ))}
          </tr>
        </tbody>
      </table>
      <p className="px-3 py-2 text-[11px] text-cabina-t3">{t("brokerage.summaryPanel.linesSources")}</p>
    </div>
  );
}

// ------------------------------------------------------------- panel

/** Transport Summary: everything above the Services (Primus + QuickApp) report. */
export default function TransportSummaryPanel({ filters }: { filters: BrokerageFilterState }) {
  const { t } = useTranslation();
  const [data, setData] = useState<SummaryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [chartMetric, setChartMetric] = useState<TransportRevenueMetric>("revenue");
  const [momMetric, setMomMetric] = useState<MomMetric>("revenue");
  const [topsLine, setTopsLine] = useState<TopsLineFilter>("ALL");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    apiGetBrokerageSummaryPanel(filters, controller.signal)
      .then((next) => setData(next))
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        setError(e instanceof Error ? e.message : t("brokerage.summaryPanel.loadError"));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters, reload, t]);

  const chartOption = useMemo(
    () => (data?.monthly.labels.length ? transportRevenueGpOption(data.monthly, chartMetric) : null),
    [data?.monthly, chartMetric],
  );

  if (loading && !data) {
    return (
      <div className="flex min-h-[30vh] items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-cabina-t1 border-t-transparent" />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rounded-[6px] border border-error-ink bg-error-wash p-5 text-center text-sm text-error-ink">
        <p>{error}</p>
        <button
          type="button"
          onClick={() => setReload((n) => n + 1)}
          className="mt-3 rounded-[6px] bg-cabina-t1 px-4 py-2 text-sm font-semibold"
          style={{ color: "#F4F1E8" }}
        >
          {t("brokerage.retry")}
        </button>
      </div>
    );
  }
  if (!data) return null;

  return (
    <div className={loading ? "opacity-70 transition-opacity" : "transition-opacity"}>
      <TransportSummaryMethodologyNotice />

      <Section title={t("brokerage.summaryPanel.overallTitle")}>
        <OverallCards data={data} />
      </Section>

      <Section title={t("brokerage.summaryPanel.stagesTitle")}>
        <StageCards cards={data.stages} />
      </Section>

      <Section title={t("brokerage.summaryPanel.linesTitle")}>
        <LinesTable data={data} />
      </Section>

      <Section
        title={t("brokerage.summaryPanel.chartSection")}
        extra={
          <Toggle
            value={chartMetric}
            onChange={setChartMetric}
            options={[
              { id: "revenue", label: t("brokerage.summaryPanel.revenue") },
              { id: "services", label: t("brokerage.summaryPanel.services") },
            ]}
          />
        }
      >
        <TransportChartPanel
          title={t("brokerage.summaryPanel.chartTitle")}
          option={chartOption}
          height={380}
          exportFilename="transport-total-invoiced-by-month"
          emptyMessage={t("brokerage.summaryPanel.noData")}
          label={t("brokerage.summaryPanel.chartTitle")}
        />
      </Section>

      <Section
        title={t("brokerage.summaryPanel.topsTitle")}
        extra={
          <Toggle
            value={topsLine}
            onChange={setTopsLine}
            options={[
              { id: "ALL", label: t("brokerage.summaryPanel.allLines") },
              ...(Object.keys(LINE_LABEL) as TransportSummaryLine[]).map((line) => ({
                id: line,
                label: LINE_LABEL[line],
              })),
            ]}
          />
        }
      >
        {(() => {
          const tops = data.topsByLine?.[topsLine] ?? data.tops;
          return (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
              <TopCard title={t("brokerage.summaryPanel.topClients")} subtitle={t("brokerage.summaryPanel.invoicedGp")} rows={tops.clients} />
              <TopCard
                title={t("brokerage.summaryPanel.topLanes")}
                subtitle={t("brokerage.summaryPanel.servicesGp")}
                rows={tops.lanes}
                byCount
                note={topsLine === "ALL" || topsLine === "LTL" || topsLine === "FTL" ? t("brokerage.summaryPanel.lanesNote") : undefined}
              />
              <TopCard title={t("brokerage.summaryPanel.topBdm")} subtitle={t("brokerage.summaryPanel.invoicedGp")} rows={tops.bdms} />
              <TopCard
                title={t("brokerage.summaryPanel.topAssignedBdm")}
                subtitle={t("brokerage.summaryPanel.invoicedGp")}
                rows={tops.assignedBdms}
              />
            </div>
          );
        })()}
      </Section>

      <Section
        title={t("brokerage.summaryPanel.momTitle")}
        extra={
          <Toggle
            value={momMetric}
            onChange={setMomMetric}
            options={[
              { id: "revenue", label: t("brokerage.summaryPanel.revenue") },
              { id: "gp", label: "GP" },
              { id: "services", label: t("brokerage.summaryPanel.services") },
            ]}
          />
        }
      >
        <MonthOverMonth data={data} metric={momMetric} />
      </Section>
    </div>
  );
}

/** Replaces `{name}` placeholders. */
function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? ""));
}
