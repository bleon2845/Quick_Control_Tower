"use client";

import { useMemo } from "react";
import type { EChartsOption } from "echarts";
import { Boxes, Layers, LayoutGrid, Rows3 } from "lucide-react";
import FinanceMetricCard from "@/components/finance/FinanceMetricCard";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import LazyEChart from "@/components/kpi/charts/LazyEChart";
import { ECHART_BASE, LEDGER_COLORS, axisStyle, tooltipStyle } from "@/components/kpi/charts/theme";
import type { ClientColor } from "@/features/storage-map/clients";
import { enumerateAisle } from "@/features/storage-map/data";
import type { SlotInfo } from "@/features/storage-map/scene";
import type { WarehouseLayout } from "@/features/storage-map/types";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  layout: WarehouseLayout;
  slotInfo: ReadonlyMap<string, SlotInfo>;
  totals: { locations: number; occupied: number };
  clientRanking: ReadonlyArray<{ client: string; locations: number }>;
  clientColors: ReadonlyMap<string, ClientColor>;
  focusClient: string | null;
  onFocusClient: (client: string | null) => void;
  /** Aisle whose levels are broken down; empty shows the whole warehouse. */
  aisleId: string;
};

type Share = { id: string; total: number; occupied: number; pct: number };

function share(id: string, total: number, occupied: number): Share {
  return { id, total, occupied, pct: total ? (occupied / total) * 100 : 0 };
}

function busiest(rows: readonly Share[]): Share | undefined {
  return [...rows].sort((a, b) => b.pct - a.pct || b.occupied - a.occupied)[0];
}

function levelOption(rows: readonly Share[]): EChartsOption {
  const max = Math.max(...rows.map((row) => row.pct), 0);
  return {
    ...ECHART_BASE,
    grid: { left: 6, right: 6, top: 22, bottom: 24 },
    tooltip: {
      trigger: "axis",
      ...tooltipStyle(),
      valueFormatter: (value) => `${Number(value).toFixed(1)}%`,
    },
    xAxis: { type: "category", data: rows.map((row) => row.id), ...axisStyle() },
    yAxis: { type: "value", max: 100, show: false },
    series: [
      {
        type: "bar",
        barMaxWidth: 38,
        data: rows.map((row) => ({
          value: Number(row.pct.toFixed(1)),
          itemStyle: {
            color: row.pct === max && max > 0 ? LEDGER_COLORS.midBar : LEDGER_COLORS.ink,
            borderRadius: [2, 2, 0, 0],
          },
        })),
        label: {
          show: true,
          position: "top",
          color: LEDGER_COLORS.ink,
          fontSize: 11,
          fontWeight: 600,
          formatter: (params) => `${Math.round(Number(params.value))}%`,
        },
      },
    ],
  };
}

/**
 * Indicators below the map, on the platform's Ledger card and chart standard:
 * occupancy gauge, busiest aisle and level, level chart and the client ranking,
 * which also highlights one client on the map.
 */
export default function StorageSummary({
  layout,
  slotInfo,
  totals,
  clientRanking,
  clientColors,
  focusClient,
  onFocusClient,
  aisleId,
}: Props) {
  const { t } = useTranslation();

  const stats = useMemo(() => {
    const aisles: Share[] = [];
    const levels = new Map<string, { total: number; occupied: number }>();
    const aisleLevels = new Map<string, Map<string, { total: number; occupied: number }>>();
    for (const aisle of layout.aisles) {
      let occupied = 0;
      const rows = enumerateAisle(aisle);
      const perLevel = new Map<string, { total: number; occupied: number }>();
      for (const row of rows) {
        const beam = row.level.charAt(0);
        const taken = slotInfo.has(row.code) ? 1 : 0;
        occupied += taken;
        for (const bucket of [levels, perLevel]) {
          const entry = bucket.get(beam) ?? { total: 0, occupied: 0 };
          entry.total += 1;
          entry.occupied += taken;
          bucket.set(beam, entry);
        }
      }
      aisles.push(share(aisle.id, rows.length, occupied));
      aisleLevels.set(aisle.id, perLevel);
    }
    const toShares = (map: Map<string, { total: number; occupied: number }>) =>
      [...map.entries()]
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([id, value]) => share(id, value.total, value.occupied));
    const warehouseLevels = toShares(levels);
    return {
      aisles,
      warehouseLevels,
      levelsByAisle: new Map([...aisleLevels.entries()].map(([id, map]) => [id, toShares(map)])),
      topAisle: busiest(aisles),
      topLevel: busiest(warehouseLevels),
      rackOccupied: aisles.reduce((sum, row) => sum + row.occupied, 0),
      rackTotal: aisles.reduce((sum, row) => sum + row.total, 0),
    };
  }, [layout, slotInfo]);

  const locations = totals.locations || stats.rackTotal;
  const occupied = totals.locations ? totals.occupied : stats.rackOccupied;
  const pct = locations ? (occupied / locations) * 100 : 0;
  const levelRows = (aisleId && stats.levelsByAisle.get(aisleId)) || stats.warehouseLevels;
  const option = useMemo(() => levelOption(levelRows), [levelRows]);
  const maxClient = Math.max(...clientRanking.map((item) => item.locations), 1);

  return (
    <section
      aria-label={t("storage.levelOccupancy")}
      className="grid gap-2.5 md:grid-cols-2 2xl:grid-cols-[minmax(22rem,1fr)_minmax(24rem,1fr)_1fr_1.2fr]"
    >
      <article
        className="flex min-w-0 flex-col rounded-[6px] border border-ledger-rule bg-ledger-surface px-3.5 py-3.5 shadow-[0_1px_2px_rgba(28,27,25,0.05)]"
        style={{ borderLeftWidth: 3, borderLeftColor: LEDGER_COLORS.midBar }}
      >
        <p className="truncate text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
          {t("storage.occupancyPct")}
        </p>
        <div className="mt-1 flex flex-1 flex-wrap items-center gap-3">
          <Gauge value={pct} label={t("storage.occupancyPct")} />
          <div>
            <p className="font-sans text-[32px] font-bold leading-none tracking-[-0.6px] text-ledger-ink tabular-nums">
              {pct.toFixed(1)}%
            </p>
            <p className="mt-2 text-[12.5px] leading-relaxed text-ledger-ink-2">
              <strong className="font-semibold text-ledger-ink">{occupied.toLocaleString()}</strong>{" "}
              {t("storage.highlightOccupied").toLowerCase()}
              <br />
              <strong className="font-semibold text-ledger-ink">
                {Math.max(locations - occupied, 0).toLocaleString()}
              </strong>{" "}
              {t("storage.highlightEmpty").toLowerCase()}
            </p>
          </div>
        </div>
      </article>

      <div className="grid grid-cols-2 gap-2.5">
        <FinanceMetricCard title={t("storage.locations")} value={locations.toLocaleString()} icon={LayoutGrid} compact />
        <FinanceMetricCard title={t("storage.highlightOccupied")} value={occupied.toLocaleString()} icon={Boxes} compact />
        <FinanceMetricCard
          title={t("storage.kpiTopAisle")}
          value={stats.topAisle ? `${stats.topAisle.id} · ${stats.topAisle.pct.toFixed(1)}%` : "—"}
          icon={Rows3}
          compact
        />
        <FinanceMetricCard
          title={t("storage.kpiTopLevel")}
          value={stats.topLevel ? `${stats.topLevel.id} · ${stats.topLevel.pct.toFixed(1)}%` : "—"}
          icon={Layers}
          compact
        />
      </div>

      <ChartCard
        title={t("storage.levelOccupancy")}
        subtitle={aisleId ? `${t("storage.captionAisle")} ${aisleId}` : t("storage.tourScopeAll")}
        height={150}
        empty={levelRows.length === 0}
      >
        <LazyEChart option={option} height={150} />
      </ChartCard>

      <ChartCard
        title={t("storage.clientLocations")}
        subtitle={t("storage.clientFocusHint")}
        height={150}
        headerExtra={
          focusClient ? (
            <button type="button" onClick={() => onFocusClient(null)} className="btn-secondary rounded-[6px] px-2.5 py-1 text-[11px] font-semibold">
              {t("storage.clientFocusClear")}
            </button>
          ) : null
        }
      >
        {clientRanking.length === 0 ? (
          <p className="text-[12px] text-ledger-ink-2">{t("storage.emptySlot")}</p>
        ) : (
          <ul className="max-h-[150px] space-y-0.5 overflow-y-auto pr-1">
            {clientRanking.map((client) => {
              const active = focusClient === client.client;
              const color = clientColors.get(client.client)?.hex ?? LEDGER_COLORS.neutral;
              return (
                <li key={client.client}>
                  <button
                    type="button"
                    aria-pressed={active}
                    onClick={() => onFocusClient(active ? null : client.client)}
                    className={`grid w-full grid-cols-[10px_minmax(5rem,8.5rem)_1fr_3.25rem] items-center gap-2 rounded-[4px] px-1.5 py-1 text-left text-[12.5px] transition ${
                      active ? "bg-ledger-mid-bg" : "hover:bg-ledger-neutral-bg"
                    } ${focusClient && !active ? "opacity-50" : ""}`}
                  >
                    <span className="h-2.5 w-2.5 rounded-[2px]" style={{ backgroundColor: color }} />
                    <span className="truncate text-ledger-ink">{client.client}</span>
                    <span className="block h-1.5 overflow-hidden rounded-[2px] bg-ledger-rule-soft">
                      <span
                        className="block h-full"
                        style={{ width: `${Math.max(1.5, (client.locations / maxClient) * 100)}%`, backgroundColor: color }}
                      />
                    </span>
                    <span className="text-right font-semibold tabular-nums text-ledger-ink">
                      {client.locations.toLocaleString()}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </ChartCard>
    </section>
  );
}

/** Half-circle gauge in Ledger colors: ink value arc over a soft track, with a needle. */
function Gauge({ value, label }: { value: number; label: string }) {
  const clamped = Math.max(0, Math.min(100, value));
  const cx = 112;
  const cy = 116;
  const radius = 80;
  const point = (fraction: number, r = radius) => {
    const angle = Math.PI * (1 - fraction);
    return { x: cx + r * Math.cos(angle), y: cy - r * Math.sin(angle) };
  };
  const arc = (from: number, to: number) => {
    const start = point(from);
    const end = point(to);
    return `M ${start.x} ${start.y} A ${radius} ${radius} 0 0 1 ${end.x} ${end.y}`;
  };
  const fraction = clamped / 100;
  const tip = point(fraction, radius - 16);
  return (
    <svg width="224" height="130" viewBox="0 0 224 130" role="img" aria-label={`${label} ${clamped.toFixed(1)}%`} className="shrink-0">
      <path d={arc(0, 1)} stroke={LEDGER_COLORS.ruleSoft} strokeWidth="15" fill="none" />
      {fraction > 0 ? <path d={arc(0, fraction)} stroke={LEDGER_COLORS.ink} strokeWidth="15" fill="none" /> : null}
      {[0, 25, 50, 75, 100].map((tick) => {
        const inner = point(tick / 100, radius + 9);
        const outer = point(tick / 100, radius + 14);
        const text = point(tick / 100, radius + 24);
        return (
          <g key={tick}>
            <line x1={inner.x} y1={inner.y} x2={outer.x} y2={outer.y} stroke={LEDGER_COLORS.ink3} strokeWidth="1.3" />
            <text x={text.x} y={text.y} textAnchor="middle" dominantBaseline="middle" fontSize="10.5" fontWeight="500" fill={LEDGER_COLORS.ink2}>
              {tick}
            </text>
          </g>
        );
      })}
      <line x1={cx} y1={cy} x2={tip.x} y2={tip.y} stroke={LEDGER_COLORS.ink} strokeWidth="3" strokeLinecap="round" />
      <circle cx={cx} cy={cy} r="7.5" fill={LEDGER_COLORS.surface} stroke={LEDGER_COLORS.ink} strokeWidth="2.5" />
      <circle cx={cx} cy={cy} r="2.8" fill={LEDGER_COLORS.midBar} />
    </svg>
  );
}
