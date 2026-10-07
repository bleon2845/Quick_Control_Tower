"use client";

import type { MouseEvent, ReactNode } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  ClipboardList,
  Container,
  DollarSign,
  LineChart,
  Package,
  type LucideIcon,
} from "lucide-react";
import { OPEN_LOGIN_EVENT } from "@/components/Header";
import { useAuth } from "@/context/AuthContext";
import { useTranslation } from "@/i18n/LanguageProvider";

/**
 * Landing "Platform" section: one card per module with an illustrative mini preview
 * of its analytics. Previews are static sample data (no API calls).
 */

type Tone = "pos" | "mid" | "neg" | "neutral";

const TONE_EDGE: Record<Tone, string> = {
  pos: "border-l-ledger-pos",
  mid: "border-l-quick-yellow",
  neg: "border-l-ledger-neg",
  neutral: "border-l-ledger-neutral",
};

function MiniKpi({ label, value, tone = "neutral" }: { label: string; value: string; tone?: Tone }) {
  return (
    <div className={`rounded-md border border-l-[3px] border-ledger-rule bg-white px-2 py-1.5 ${TONE_EDGE[tone]}`}>
      <p className="truncate text-[8.5px] font-semibold tracking-wide text-ledger-ink-3">{label}</p>
      <p className="text-sm font-semibold tabular-nums tracking-tight text-ledger-ink">{value}</p>
    </div>
  );
}

function KpiRow({ items }: { items: Array<[string, string, Tone?]> }) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {items.map(([label, value, tone]) => (
        <MiniKpi key={label} label={label} value={value} tone={tone} />
      ))}
    </div>
  );
}

function MiniTable({ head, rows }: { head: string[]; rows: Array<Array<string | [string, Tone]>> }) {
  const toneCell: Record<Tone, string> = {
    pos: "bg-ledger-pos-bg text-ledger-pos font-semibold",
    mid: "bg-ledger-mid-bg text-ledger-mid font-semibold",
    neg: "bg-ledger-neg-bg text-ledger-neg font-semibold",
    neutral: "",
  };
  return (
    <table className="mt-2.5 w-full border-collapse text-[10px] tabular-nums text-ledger-ink">
      <thead>
        <tr className="border-b-2 border-quick-yellow bg-[#2A2925] text-[8.5px] font-semibold tracking-wide text-[#F4F1E8]">
          {head.map((h, i) => (
            <th key={h} className={`px-2 py-1 ${i === 0 ? "text-left" : "text-right"}`}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, ri) => (
          <tr key={ri} className="border-b border-ledger-rule-soft bg-white">
            {row.map((cell, i) => {
              const [text, tone] = Array.isArray(cell) ? cell : [cell, "neutral" as Tone];
              return (
                <td key={i} className={`px-2 py-[3px] ${i === 0 ? "text-left" : "text-right"} ${toneCell[tone]}`}>
                  {text}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function KpiPreview() {
  const bars = [2210, 2340, 2580, 2410, 2690, 2760, 2480, 2650, 2590, 1908];
  const line = [95, 96, 94, 96, 97, 96, 97, 97, 96, 96];
  const max = Math.max(...bars);
  const w = 100 / bars.length;
  return (
    <>
      <KpiRow
        items={[
          ["TOTAL ORDERS", "24,618", "pos"],
          ["ON TIME", "96.4%", "pos"],
          ["IN FULL", "98.9%", "mid"],
        ]}
      />
      <svg viewBox="0 0 100 44" preserveAspectRatio="none" className="mt-3 block h-[88px] w-full">
        {bars.map((v, i) => (
          <rect key={i} x={i * w + w * 0.18} y={44 - (44 * v) / max} width={w * 0.64} height={(44 * v) / max} fill="#1C1B19" />
        ))}
        <polyline
          points={line.map((v, i) => `${(i + 0.5) * w},${4 + (97 - v) * 5}`).join(" ")}
          fill="none"
          stroke="#B8860B"
          strokeWidth="1.6"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    </>
  );
}

function FinancesPreview() {
  return (
    <>
      <KpiRow
        items={[
          ["TOTAL BUDGET", "$1.02M", "mid"],
          ["CLOSING FORECAST", "$987K"],
          ["% COMPL.", "96.8%", "mid"],
        ]}
      />
      <MiniTable
        head={["BL", "FORECAST", "% COMPL."]}
        rows={[
          ["FTL", "398,200", ["94.81%", "mid"]],
          ["LTL", "186,800", ["103.78%", "pos"]],
          ["WH QUICK", "232,874", ["105.85%", "pos"]],
          ["DRAYAGE", "103,500", ["86.25%", "neg"]],
        ]}
      />
    </>
  );
}

function CommercialPreview() {
  const ranking: Array<[string, number, string]> = [
    ["Salesperson A", 92, "$920K"],
    ["Salesperson B", 76, "$760K"],
    ["Salesperson C", 61, "$610K"],
    ["Salesperson D", 54, "$540K"],
  ];
  return (
    <>
      <KpiRow
        items={[
          ["DEALS", "412", "pos"],
          ["WON", "168", "pos"],
          ["CONVERSION", "38.2%", "mid"],
        ]}
      />
      <div className="mt-3 space-y-1.5">
        {ranking.map(([name, pct, amount]) => (
          <div key={name} className="grid grid-cols-[88px_1fr_44px] items-center gap-2 text-[10px] text-ledger-ink">
            <span className="truncate">{name}</span>
            <span className="h-2 overflow-hidden rounded-sm bg-ledger-rule-soft">
              <span className="block h-full rounded-sm bg-ledger-ink" style={{ width: `${pct}%` }} />
            </span>
            <b className="text-right tabular-nums">{amount}</b>
          </div>
        ))}
      </div>
    </>
  );
}

function WarehousePreview() {
  const distribution: Array<[number, string]> = [
    [3, "#A8332B"],
    [6, "#C98A5A"],
    [15, "#D9A800"],
    [8, "#C9B458"],
    [6, "#A9A498"],
    [10, "#5C5850"],
    [7, "#8D887D"],
    [9, "#4F8F74"],
    [36, "#1F6F4A"],
  ];
  const orders: Array<[string, string, string, Tone]> = [
    ["LANDERS · SO-219402", "26h 10m", "Urgent", "neg"],
    ["BENECASA · SO-219377", "5h 42m", "P1", "neg"],
    ["ACME · SO-219433", "2h 18m", "P2", "mid"],
  ];
  const chip: Record<Tone, string> = {
    neg: "bg-ledger-neg-bg text-ledger-neg",
    mid: "bg-ledger-mid-bg text-ledger-mid",
    pos: "bg-ledger-pos-bg text-ledger-pos",
    neutral: "bg-ledger-neutral-bg text-ledger-ink-2",
  };
  return (
    <>
      <KpiRow
        items={[
          ["UNPROCESSED", "486", "mid"],
          ["IN PROCESS", "214"],
          ["FINISHED", "584", "pos"],
        ]}
      />
      <div className="mt-3 flex h-3 overflow-hidden rounded-sm">
        {distribution.map(([pct, color], i) => (
          <span key={i} style={{ width: `${pct}%`, background: color }} />
        ))}
      </div>
      <div className="mt-2 space-y-1">
        {orders.map(([order, wait, priority, tone]) => (
          <div
            key={order}
            className="flex items-center justify-between rounded border border-ledger-rule-soft bg-white px-2 py-1 text-[10px] text-ledger-ink"
          >
            <span className="truncate">{order}</span>
            <span className="flex shrink-0 items-center gap-1.5 tabular-nums">
              {wait}
              <span className={`rounded px-1.5 py-px text-[9px] font-semibold ${chip[tone]}`}>{priority}</span>
            </span>
          </div>
        ))}
      </div>
    </>
  );
}

/** Tile-grid map: [column, row, services]. Sample volumes only. */
const STATE_TILES: Record<string, [number, number, number]> = {
  AK: [0, 0, 2], ME: [10, 0, 4], VT: [9, 1, 2], NH: [10, 1, 3], WA: [0, 2, 22], ID: [1, 2, 4], MT: [2, 2, 3],
  ND: [3, 2, 2], MN: [4, 2, 18], IL: [5, 2, 61], WI: [6, 2, 16], MI: [7, 2, 29], NY: [8, 2, 44], RI: [9, 2, 2],
  MA: [10, 2, 17], OR: [0, 3, 12], NV: [1, 3, 14], WY: [2, 3, 1], SD: [3, 3, 2], IA: [4, 3, 9], IN: [5, 3, 27],
  OH: [6, 3, 48], PA: [7, 3, 52], NJ: [8, 3, 66], CT: [9, 3, 8], CA: [0, 4, 118], UT: [1, 4, 11], CO: [2, 4, 19],
  NE: [3, 4, 6], MO: [4, 4, 21], KY: [5, 4, 18], WV: [6, 4, 3], VA: [7, 4, 24], MD: [8, 4, 15], DE: [9, 4, 4],
  AZ: [1, 5, 26], NM: [2, 5, 5], KS: [3, 5, 8], AR: [4, 5, 9], TN: [5, 5, 34], NC: [6, 5, 41], SC: [7, 5, 22],
  DC: [8, 5, 1], OK: [3, 6, 12], LA: [4, 6, 17], MS: [5, 6, 7], AL: [6, 6, 19], GA: [7, 6, 72], HI: [0, 7, 1],
  TX: [3, 7, 142], FL: [8, 7, 186],
};

function tileColor(services: number): string {
  if (services > 120) return "#1C1B19";
  if (services > 60) return "#5C5850";
  if (services > 25) return "#A9A498";
  if (services > 8) return "#DDD8CC";
  return "#ECE8DF";
}

function TransportPreview() {
  return (
    <div className="grid grid-cols-[1fr_1.3fr] gap-3">
      <div className="space-y-2">
        <MiniKpi label="INVOICED" value="$3.28M" tone="pos" />
        <MiniKpi label="AVG MARGIN" value="17.4%" tone="neg" />
        <MiniKpi label="PENDING BOOKING" value="9" tone="mid" />
      </div>
      <svg viewBox="0 0 110 80" className="h-full max-h-[150px] w-full">
        {Object.entries(STATE_TILES).map(([code, [col, row, services]]) => (
          <rect key={code} x={col * 10} y={row * 10} width="9" height="9" rx="1.5" fill={tileColor(services)} />
        ))}
      </svg>
    </div>
  );
}

function RatesPreview() {
  return (
    <>
      <KpiRow
        items={[
          ["MASTER ROWS", "12,480", "mid"],
          ["LAST RUN", "#184"],
          ["CARRIERS", "3", "pos"],
        ]}
      />
      <MiniTable
        head={["ZIP → ZIP", "CARRIER", "RATE"]}
        rows={[
          ["33166 → 77002", "FedEx Ground", "$12.84"],
          ["33166 → 30301", "UPS Ground", "$9.71"],
          ["33166 → 07102", "FedEx Home", "$18.36"],
          ["33166 → 90001", "USPS Priority", "$15.20"],
        ]}
      />
    </>
  );
}

const MODULES: Array<{ key: string; icon: LucideIcon; href: string; preview: ReactNode }> = [
  { key: "kpi", icon: LineChart, href: "/platform/customer-kpi/inbound", preview: <KpiPreview /> },
  { key: "finances", icon: DollarSign, href: "/platform/finances/dashboard", preview: <FinancesPreview /> },
  { key: "commercial", icon: BarChart3, href: "/platform/commercial", preview: <CommercialPreview /> },
  { key: "warehouse", icon: ClipboardList, href: "/platform/operational-overview", preview: <WarehousePreview /> },
  { key: "transport", icon: Container, href: "/platform/brokerage", preview: <TransportPreview /> },
  { key: "rates", icon: Package, href: "/platform/rates", preview: <RatesPreview /> },
];

export default function ModulesShowcase() {
  const { t } = useTranslation();
  const { user } = useAuth();

  // Visitors without a session get the login modal instead of a redirect round trip.
  const onOpen = (event: MouseEvent<HTMLAnchorElement>) => {
    if (user) return;
    event.preventDefault();
    window.dispatchEvent(new Event(OPEN_LOGIN_EVENT));
  };

  return (
    <section id="plataforma" className="scroll-mt-20 pt-16 sm:pt-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ledger-mid">
          {t("features.section")}
        </p>
        <h2 className="mt-1.5 font-serif text-3xl font-normal tracking-tight text-ledger-ink sm:text-4xl">
          {t("features.title")} {t("features.titleHighlight")}
        </h2>
        <p className="mt-2 max-w-3xl text-[15px] leading-relaxed text-ledger-ink-2">
          {t("features.subtitle")} {t("landing.modules.live")}
        </p>

        <div className="mt-7 grid gap-[18px] sm:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((module) => (
            <Link
              key={module.key}
              href={module.href}
              onClick={onOpen}
              className="group flex flex-col overflow-hidden rounded-xl border border-ledger-rule bg-ledger-surface transition duration-300 hover:-translate-y-1.5 hover:border-quick-yellow hover:shadow-[0_0_0_2px_#FDD402,0_22px_44px_rgba(28,27,25,0.15)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-quick-yellow"
            >
              <div
                className="h-[190px] overflow-hidden border-b border-ledger-rule bg-[#F4F1EA] px-4 py-3.5 transition-colors duration-300 group-hover:bg-white"
                aria-hidden
              >
                {module.preview}
              </div>
              <div className="flex flex-1 flex-col px-[18px] py-4">
                <div className="flex items-center gap-2.5">
                  <span className="grid h-[34px] w-[34px] place-items-center rounded-lg bg-ledger-ink text-quick-yellow transition-colors duration-300 group-hover:bg-quick-yellow group-hover:text-ledger-ink">
                    <module.icon className="h-[17px] w-[17px]" />
                  </span>
                  <h3 className="text-base font-semibold text-ledger-ink">
                    {t(`landing.modules.items.${module.key}.name`)}
                  </h3>
                  <span className="ml-auto text-[10.5px] font-semibold uppercase tracking-wider text-ledger-ink-3">
                    {t(`landing.modules.items.${module.key}.source`)}
                  </span>
                </div>
                <p className="mt-2.5 flex-1 text-[13px] leading-relaxed text-ledger-ink-2">
                  {t(`landing.modules.items.${module.key}.description`)}
                </p>
                <span className="-ml-3 mt-3 inline-flex items-center gap-1.5 self-start rounded-md px-3 py-1.5 text-[12.5px] font-semibold text-ledger-ink-3 transition-colors duration-300 group-hover:bg-quick-yellow group-hover:text-ledger-ink">
                  {t("landing.modules.open")}
                  <ArrowRight className="h-3.5 w-3.5 transition-transform duration-300 group-hover:translate-x-0.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
