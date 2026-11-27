"use client";

import { useMemo, useState, type ReactNode } from "react";
import { Container, Flag, Layers, Package, Plane, Ship, Truck, Users, Warehouse, type LucideIcon } from "lucide-react";
import { formatNumber } from "@/lib/kpiFormat";
import type { FreightQuoteCount, FreightQuoteMonthSummary } from "@/types/public-quotes";

const INK = "#1C1B19";
const INK2 = "#5C5850";
const INK3 = "#8D887D";
const POS = "#1F6F4A";
const NEG = "#A8332B";
const NEUTRAL = "#A9A498";
const RULE = "#E8E4DA";

function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

function blIcon(label: string): LucideIcon {
  const key = label.toUpperCase();
  if (key.includes("FTL") || key.includes("LTL")) return Truck;
  if (key.includes("WH") || key.includes("WAREHOUSE")) return Warehouse;
  if (key.includes("DRAY")) return Container;
  if (key.includes("AIR")) return Plane;
  if (key.includes("OCEAN") || key.includes("SEA")) return Ship;
  return Package;
}

/** Business-line slices, in summary order. */
const LINE_COLORS = ["#1C1B19", "#D9A800", "#8D887D", "#5C5850", "#C9C3B5"];

const STATUS_COLORS: Record<string, string> = {
  Quoted: "#D9A800",
  "Awaiting a Response": "#C9B458",
  "Pending Review": "#8D887D",
  Won: POS,
  Lost: NEG,
  Cancelled: NEUTRAL,
  "Working On The Price": "#4C6A8A",
};

const CLOSED_STATUSES = new Set(["Won", "Lost", "Cancelled"]);

type LineMetric = "quotes" | "sale";

/** Inline on purpose: the Ledger theme remaps the `text-cabina-t1` class to ink. */
const ON_DARK = "#FFFFFF";

type QuoteMonthSummaryProps = {
  summary: FreightQuoteMonthSummary;
  monthLabel: string;
  selectedService: string;
  selectedPreparer: string;
  onSelectService: (service: string) => void;
  onSelectPreparer: (email: string) => void;
  t: (key: string) => string;
};

function pct(count: number, total: number): string {
  if (total <= 0) return "0.0%";
  return `${((count / total) * 100).toFixed(1)}%`;
}

function countOf(items: FreightQuoteCount[], key: string): number {
  return items.find((item) => item.key === key)?.count ?? 0;
}

function openQuoteCount(items: FreightQuoteCount[], fallbackTotal: number, reported?: number): number {
  if (reported != null) return reported;
  const closed = items.reduce(
    (sum, item) => (CLOSED_STATUSES.has(item.key) ? sum + item.count : sum),
    0,
  );
  return Math.max(0, fallbackTotal - closed);
}

function lineMetricValue(item: FreightQuoteCount, metric: LineMetric): number {
  return metric === "sale" ? item.sale ?? 0 : item.count;
}

export function preparerLabel(email: string): string {
  const local = email.split("@")[0] ?? email;
  return local
    .split(/[._-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
    .join(" ");
}

function CardHeader({
  icon: Icon,
  title,
  hint,
  action,
}: {
  icon: typeof Layers;
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-cabina-b1 px-4 py-2.5">
      <h3 className="flex min-w-0 items-center gap-2 text-[13px] font-semibold text-cabina-t1">
        <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden />
        {title}
      </h3>
      {action ?? (hint ? <span className="truncate text-[11.5px] text-cabina-t3">{hint}</span> : null)}
    </div>
  );
}

function Track({ value, max, color }: { value: number; max: number; color: string }) {
  const width = max > 0 ? Math.max((value / max) * 100, value > 0 ? 2 : 0) : 0;
  return (
    <span className="block h-1.5 overflow-hidden rounded-full bg-ledger-rule-soft">
      <span className="block h-full rounded-full" style={{ width: `${width}%`, background: color }} />
    </span>
  );
}

function Donut({
  items,
  total,
  active,
  onHover,
  onSelect,
  totalLabel,
  formatValue = formatNumber,
}: {
  items: FreightQuoteCount[];
  total: number;
  active: string | null;
  onHover: (key: string | null) => void;
  onSelect: (key: string) => void;
  totalLabel: string;
  formatValue?: (value: number) => string;
}) {
  const radius = 60;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const focused = active ? items.find((item) => item.key === active) : undefined;

  return (
    <svg viewBox="0 0 160 160" className="h-[150px] w-[150px] shrink-0" role="img" aria-label={totalLabel}>
      <circle cx="80" cy="80" r={radius} fill="none" stroke={RULE} strokeWidth="20" />
      {total > 0
        ? items.map((item, index) => {
            if (item.count <= 0) return null;
            const length = (circumference * item.count) / total;
            const dash = `${Math.max(length - 2, 0.5)} ${circumference - Math.max(length - 2, 0.5)}`;
            const slice = (
              <circle
                key={item.key}
                cx="80"
                cy="80"
                r={radius}
                fill="none"
                stroke={LINE_COLORS[index % LINE_COLORS.length]}
                strokeWidth={active === item.key ? 26 : 20}
                strokeDasharray={dash}
                strokeDashoffset={-offset}
                transform="rotate(-90 80 80)"
                className="cursor-pointer transition-[stroke-width] duration-200"
                onMouseEnter={() => onHover(item.key)}
                onMouseLeave={() => onHover(null)}
                onClick={() => onSelect(item.key)}
              />
            );
            offset += length;
            return slice;
          })
        : null}
      <text x="80" y="80" textAnchor="middle" fontSize="22" fontWeight="600" fill={INK}>
        {formatValue(focused ? focused.count : total)}
      </text>
      <text x="80" y="98" textAnchor="middle" fontSize="11" fill={INK3}>
        {focused ? focused.key : totalLabel}
      </text>
    </svg>
  );
}

function MiniStat({ label, value, detail, tone }: { label: string; value: string; detail: string; tone?: "pos" }) {
  return (
    <div className="rounded-[6px] border border-cabina-b1 bg-cabina-s2 px-3 py-2">
      <p className="text-[10.5px] font-semibold uppercase tracking-wide text-cabina-t3">{label}</p>
      <p className="mt-0.5 flex flex-wrap items-baseline gap-x-1.5">
        <span className={`text-base font-semibold tabular-nums ${tone === "pos" ? "text-ledger-pos" : "text-cabina-t1"}`}>
          {value}
        </span>
        <span className="text-[11px] text-cabina-t2">{detail}</span>
      </p>
    </div>
  );
}

const ROW_BUTTON =
  "grid w-full items-center gap-2 rounded-[5px] px-1.5 py-1.5 text-left text-xs transition-colors hover:bg-cabina-s2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-quick-yellow";

export default function QuoteMonthSummary({
  summary,
  monthLabel,
  selectedService,
  selectedPreparer,
  onSelectService,
  onSelectPreparer,
  t,
}: QuoteMonthSummaryProps) {
  const [hoveredLine, setHoveredLine] = useState<string | null>(null);
  const [lineMetric, setLineMetric] = useState<LineMetric>("quotes");
  const total = summary.total;
  const lines = summary.by_service;
  const lineItems = lines.map((item) => ({
    key: item.key,
    count: lineMetricValue(item, lineMetric),
  }));
  const lineTotal =
    lineMetric === "sale"
      ? (summary.total_sale ?? lineItems.reduce((sum, item) => sum + item.count, 0))
      : total;
  const lineMax = Math.max(0, ...lineItems.map((item) => item.count));
  const topLine = lineItems.find((item) => item.count === lineMax && lineMax > 0);
  const linesWithQuotes = lineItems.filter((item) => item.count > 0).length;

  const users = useMemo(
    () => [...summary.by_preparer].sort((a, b) => b.count - a.count || a.key.localeCompare(b.key)),
    [summary.by_preparer],
  );
  const userMax = users[0]?.count ?? 0;

  const statuses = summary.by_status;
  const statusMax = Math.max(0, ...statuses.map((item) => item.count));
  const won = countOf(statuses, "Won");
  const answered = won + countOf(statuses, "Lost");
  const open = openQuoteCount(statuses, total, summary.open);
  const funnel = [
    { key: "created", label: t("brokerage.freightQuotes.created"), count: total, color: INK },
    { key: "answered", label: t("brokerage.freightQuotes.answered"), count: answered, color: INK2 },
    { key: "won", label: t("brokerage.freightQuotes.won"), count: won, color: POS },
  ];

  const toggleService = (key: string) => onSelectService(selectedService === key ? "" : key);
  const togglePreparer = (key: string) => onSelectPreparer(selectedPreparer === key ? "" : key);
  const activeLine = hoveredLine ?? (selectedService || null);
  const quotesWord = t("brokerage.freightQuotes.quotesWord");
  const lineTotalLabel =
    lineMetric === "sale" ? t("brokerage.freightQuotes.shareSale") : quotesWord;
  const formatLineValue = lineMetric === "sale" ? formatUsd : formatNumber;

  return (
    <section className="mb-6">
      <div className="mb-3 mt-6 flex flex-wrap items-end justify-between gap-2 border-t-2 border-cabina-t1 pt-2">
        <h2 className="font-serif text-xl font-normal text-cabina-t1">{t("brokerage.freightQuotes.performance")}</h2>
        <span className="text-[11.5px] text-cabina-t3">
          {monthLabel} · {formatNumber(total)} {quotesWord}
        </span>
      </div>

      <div className="grid items-stretch gap-3 lg:grid-cols-3">
        {/* By business line */}
        <article className="flex flex-col overflow-hidden rounded-[6px] border border-cabina-b1 bg-cabina-s1 shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
          <CardHeader
            icon={Layers}
            title={t("brokerage.freightQuotes.byLine")}
            action={
              <div className="flex shrink-0 gap-1" role="group" aria-label={t("brokerage.freightQuotes.shareMetric")}>
                {(["quotes", "sale"] as LineMetric[]).map((metric) => (
                  <button
                    key={metric}
                    type="button"
                    onClick={() => setLineMetric(metric)}
                    className={`rounded-[3px] px-2 py-0.5 text-[10.5px] font-semibold ${
                      lineMetric === metric
                        ? "bg-quick-yellow text-cabina-t1"
                        : "border border-cabina-b1 text-cabina-t2"
                    }`}
                  >
                    {metric === "sale"
                      ? t("brokerage.freightQuotes.shareSale")
                      : t("brokerage.freightQuotes.shareQuotes")}
                  </button>
                ))}
              </div>
            }
          />
          <div className="flex flex-1 flex-col px-4 py-3">
            <div className="flex items-center gap-4">
              <Donut
                items={lineItems}
                total={lineTotal}
                active={activeLine}
                onHover={setHoveredLine}
                onSelect={toggleService}
                totalLabel={lineTotalLabel}
                formatValue={formatLineValue}
              />
              <div className="grid flex-1 gap-2">
                <MiniStat
                  label={t("brokerage.freightQuotes.topLine")}
                  value={topLine?.key ?? "—"}
                  detail={
                    topLine ? `${formatLineValue(topLine.count)} · ${pct(topLine.count, lineTotal)}` : ""
                  }
                />
                <MiniStat
                  label={t("brokerage.freightQuotes.linesWithQuotes")}
                  value={`${linesWithQuotes} / ${lines.length}`}
                  detail={t("brokerage.freightQuotes.thisMonth")}
                />
              </div>
            </div>
            <div className="mt-3 flex min-h-0 flex-1 flex-col">
              {lineItems.map((item, index) => {
                const Icon = blIcon(item.key);
                const color = LINE_COLORS[index % LINE_COLORS.length];
                const selected = selectedService === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => toggleService(item.key)}
                    onMouseEnter={() => setHoveredLine(item.key)}
                    onMouseLeave={() => setHoveredLine(null)}
                    className={`${ROW_BUTTON} min-h-0 flex-1 grid-cols-[10px_minmax(0,7.5rem)_1fr_minmax(2.25rem,auto)_3.25rem] content-center ${
                      selected || hoveredLine === item.key ? "bg-cabina-s2 shadow-[inset_3px_0_0_#FDD402]" : ""
                    }`}
                  >
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ background: color }} />
                    <span className="flex min-w-0 items-center gap-1.5 truncate font-semibold text-cabina-t1">
                      <Icon className="h-3.5 w-3.5 shrink-0 text-cabina-t2" strokeWidth={1.75} aria-hidden />
                      {item.key}
                    </span>
                    <Track value={item.count} max={lineMax} color={color} />
                    <span className="text-right font-semibold tabular-nums text-cabina-t1">
                      {formatLineValue(item.count)}
                    </span>
                    <span className="text-right tabular-nums text-cabina-t3">{pct(item.count, lineTotal)}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </article>

        {/* By user */}
        <article className="flex flex-col overflow-hidden rounded-[6px] border border-cabina-b1 bg-cabina-s1 shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
          <CardHeader icon={Users} title={t("brokerage.freightQuotes.byUser")} />
          <div className="flex flex-1 flex-col px-4 py-3">
            {users.map((item, index) => {
              const selected = selectedPreparer === item.key;
              const leader = index === 0 && item.count > 0;
              return (
                <button
                  key={item.key}
                  type="button"
                  aria-pressed={selected}
                  title={item.key}
                  onClick={() => togglePreparer(item.key)}
                  className={`${ROW_BUTTON} min-h-0 flex-1 grid-cols-[1.5rem_1fr] content-center gap-3 py-2 ${
                    selected ? "bg-cabina-s2 shadow-[inset_3px_0_0_#FDD402]" : ""
                  }`}
                >
                  <span
                    className={`grid h-6 w-6 place-items-center rounded-full text-[10.5px] font-bold ${
                      leader ? "bg-quick-yellow text-cabina-t1" : "bg-ledger-ink"
                    }`}
                    style={leader ? undefined : { color: ON_DARK }}
                  >
                    {index + 1}
                  </span>
                  <span className="min-w-0">
                    <span className="flex items-baseline justify-between gap-2">
                      <span className="truncate text-[13px] font-semibold text-cabina-t1">{preparerLabel(item.key)}</span>
                      <span className="shrink-0 text-[11.5px] tabular-nums text-cabina-t3">
                        {formatNumber(item.count)} · {pct(item.count, total)}
                      </span>
                    </span>
                    <span className="mt-1.5 block">
                      <Track value={item.count} max={userMax} color={leader ? "#FDD402" : INK} />
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </article>

        {/* Status */}
        <article className="flex flex-col overflow-hidden rounded-[6px] border border-cabina-b1 bg-cabina-s1 shadow-[0_1px_2px_rgba(28,27,25,0.05)]">
          <CardHeader icon={Flag} title={t("brokerage.freightQuotes.byStatus")} hint={t("brokerage.freightQuotes.funnelHint")} />
          <div className="flex flex-1 flex-col px-4 py-3">
            <div className="space-y-1.5">
              {funnel.map((stage) => {
                const share = total > 0 ? (stage.count / total) * 100 : 0;
                return (
                  <div key={stage.key} className="flex items-center gap-2.5">
                    <div
                      className="flex h-7 items-center rounded-[3px] px-2.5 text-xs font-semibold transition-[width] duration-500"
                      style={{ width: `${Math.max(share * 0.78, 30)}%`, background: stage.color, color: ON_DARK }}
                    >
                      {stage.label}
                    </div>
                    <span className="whitespace-nowrap text-[11.5px] text-cabina-t2">
                      <b className="text-cabina-t1">{formatNumber(stage.count)}</b> · {pct(stage.count, total)}
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="mt-3 flex flex-1 flex-col justify-between border-t border-cabina-b1 pt-2">
              {statuses.map((item) => {
                const color = STATUS_COLORS[item.key] ?? NEUTRAL;
                return (
                  <div key={item.key} className="grid grid-cols-[10px_minmax(0,9rem)_1fr_2rem_3rem] items-center gap-2 px-1.5 py-1 text-xs">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
                    <span className="truncate font-semibold text-cabina-t1">{item.key}</span>
                    <Track value={item.count} max={statusMax} color={color} />
                    <span className="text-right font-semibold tabular-nums text-cabina-t1">{formatNumber(item.count)}</span>
                    <span className="text-right tabular-nums text-cabina-t3">{pct(item.count, total)}</span>
                  </div>
                );
              })}
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <MiniStat
                label={t("brokerage.freightQuotes.winRate")}
                value={total > 0 ? pct(won, total) : "—"}
                detail={t("brokerage.freightQuotes.winRateHint")}
                tone="pos"
              />
              <MiniStat
                label={t("brokerage.freightQuotes.open")}
                value={formatNumber(open)}
                detail={t("brokerage.freightQuotes.openHint").replace("{pct}", pct(open, total))}
              />
            </div>
          </div>
        </article>
      </div>
    </section>
  );
}
