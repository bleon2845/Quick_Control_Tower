"use client";

import { useMemo } from "react";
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

/**
 * Horizontal summary above the map: occupancy gauge, busiest aisle and level,
 * level breakdown, and the client list that highlights one client on the map.
 * Uses literal colors (not text-white / quick-* utilities) so the platform's
 * light ledger theme cannot repaint it.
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

  return (
    <section className="shrink-0 overflow-hidden rounded-xl border border-[#FDD402]/40 bg-[#0A0A0A] text-[#ffffff]">
      <div className="flex flex-wrap items-stretch gap-x-4 gap-y-3 px-4 py-3">
        <Gauge value={pct} label={t("storage.occupancyPct")} />

        <div className="grid min-w-[16rem] flex-1 grid-cols-2 gap-2 lg:max-w-[30rem]">
          <Kpi label={t("storage.totalLocations")} value={locations.toLocaleString()} />
          <Kpi label={t("storage.occupiedTotal")} value={occupied.toLocaleString()} />
          <Kpi
            label={t("storage.topAisle")}
            value={stats.topAisle ? `${t("storage.captionAisle")} ${stats.topAisle.id}` : "—"}
            detail={stats.topAisle ? `${stats.topAisle.pct.toFixed(1)}%` : undefined}
            accent
          />
          <Kpi
            label={t("storage.topLevel")}
            value={stats.topLevel ? `${t("storage.level")} ${stats.topLevel.id}` : "—"}
            detail={stats.topLevel ? `${stats.topLevel.pct.toFixed(1)}%` : undefined}
            accent
          />
        </div>

        <div className="flex min-w-[16rem] flex-1 flex-col rounded-lg border border-white/15 bg-[#141414] px-3 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#FDD402]">
            {t("storage.levelOccupancy")} ·{" "}
            <span className="text-[#ffffff]">
              {aisleId ? `${t("storage.captionAisle")} ${aisleId}` : t("storage.tourScopeAll")}
            </span>
          </p>
          <div className="mt-2 flex min-h-[4.5rem] flex-1 items-end gap-2">
            {levelRows.map((row) => (
              <div key={row.id} className="flex min-w-0 flex-1 flex-col items-center gap-1" title={`${row.occupied}/${row.total}`}>
                <span className="text-[11px] font-semibold text-[#ffffff]">{Math.round(row.pct)}%</span>
                <div className="relative h-12 w-full max-w-[2.5rem] overflow-hidden rounded-sm bg-[#2A2A2A]">
                  <div
                    className="absolute inset-x-0 bottom-0 rounded-sm"
                    style={{ height: `${Math.min(row.pct, 100)}%`, backgroundColor: levelColor(row.pct) }}
                  />
                </div>
                <span className="text-[11px] font-bold text-[#FDD402]">{row.id}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 border-t border-white/10 px-4 py-2">
        <span className="shrink-0 text-[10px] font-semibold uppercase tracking-wider text-[#FDD402]">
          {t("storage.clients")}
        </span>
        <div className="flex min-w-0 flex-1 gap-1.5 overflow-x-auto pb-0.5">
          {clientRanking.length === 0 ? (
            <span className="text-[12px] text-[#a3a3a3]">{t("storage.emptySlot")}</span>
          ) : (
            clientRanking.map((client) => {
              const active = focusClient === client.client;
              const dimmed = focusClient !== null && !active;
              const percent = locations ? (client.locations / locations) * 100 : 0;
              return (
                <button
                  key={client.client}
                  type="button"
                  aria-pressed={active}
                  aria-label={client.client}
                  title={t("storage.clientFocusHint")}
                  onClick={() => onFocusClient(active ? null : client.client)}
                  className={`flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] transition-colors ${
                    active
                      ? "border-[#FDD402] bg-[#FDD402] text-[#0A0A0A]"
                      : "border-white/15 bg-[#1A1A1A] text-[#f5f5f5] hover:border-[#FDD402]"
                  } ${dimmed ? "opacity-50" : ""}`}
                >
                  <span
                    className="inline-block h-3 w-3 shrink-0 rounded-sm border border-black/30"
                    style={{ backgroundColor: clientColors.get(client.client)?.hex ?? "#8d9299" }}
                  />
                  <span className="max-w-[10rem] truncate font-medium">{client.client}</span>
                  <span className={active ? "text-[#0A0A0A]" : "text-[#a3a3a3]"}>
                    {client.locations.toLocaleString()} · {percent.toFixed(1)}%
                  </span>
                </button>
              );
            })
          )}
        </div>
        {focusClient ? (
          <button
            type="button"
            onClick={() => onFocusClient(null)}
            className="shrink-0 rounded-md border border-[#FDD402] px-2 py-1 text-[11px] font-semibold text-[#FDD402] hover:bg-[#FDD402] hover:text-[#0A0A0A]"
          >
            {t("storage.clientFocusClear")}
          </button>
        ) : null}
      </div>
    </section>
  );
}

function levelColor(pct: number): string {
  if (pct >= 85) return "#e11d48";
  if (pct >= 60) return "#FDD402";
  return "#22c55e";
}

function Kpi({ label, value, detail, accent }: { label: string; value: string; detail?: string; accent?: boolean }) {
  return (
    <div className="rounded-lg border border-white/15 bg-[#141414] px-3 py-2">
      <p className="truncate text-[10px] font-semibold uppercase tracking-wider text-[#a3a3a3]">{label}</p>
      <p className="mt-0.5 flex items-baseline justify-between gap-2">
        <span className={`truncate text-[18px] font-bold leading-tight ${accent ? "text-[#FDD402]" : "text-[#ffffff]"}`}>
          {value}
        </span>
        {detail ? <span className="shrink-0 text-[13px] font-semibold text-[#ffffff]">{detail}</span> : null}
      </p>
    </div>
  );
}

/** Speedometer: green to 60%, yellow to 85%, red above, with a needle at the value. */
function Gauge({ value, label }: { value: number; label: string }) {
  const clamped = Math.max(0, Math.min(100, value));
  const cx = 80;
  const cy = 78;
  const radius = 62;
  const point = (fraction: number, r = radius) => {
    const angle = Math.PI * (1 - fraction);
    return { x: cx + r * Math.cos(angle), y: cy - r * Math.sin(angle) };
  };
  const arc = (from: number, to: number) => {
    const start = point(from);
    const end = point(to);
    return `M ${start.x} ${start.y} A ${radius} ${radius} 0 0 1 ${end.x} ${end.y}`;
  };
  const needle = point(clamped / 100, radius - 14);
  return (
    <div className="flex w-40 shrink-0 flex-col items-center justify-center">
      <svg viewBox="0 0 160 92" className="h-[5.5rem] w-40" role="img" aria-label={`${label} ${clamped.toFixed(1)}%`}>
        <path d={arc(0, 1)} stroke="#2A2A2A" strokeWidth="14" fill="none" />
        <path d={arc(0, 0.6)} stroke="#22c55e" strokeWidth="14" fill="none" opacity="0.85" />
        <path d={arc(0.6, 0.85)} stroke="#FDD402" strokeWidth="14" fill="none" opacity="0.9" />
        <path d={arc(0.85, 1)} stroke="#e11d48" strokeWidth="14" fill="none" opacity="0.9" />
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const outer = point(tick, radius + 9);
          const inner = point(tick, radius + 4);
          return <line key={tick} x1={inner.x} y1={inner.y} x2={outer.x} y2={outer.y} stroke="#6b6b6b" strokeWidth="1.5" />;
        })}
        <line x1={cx} y1={cy} x2={needle.x} y2={needle.y} stroke="#ffffff" strokeWidth="3.5" strokeLinecap="round" />
        <circle cx={cx} cy={cy} r="7" fill="#FDD402" stroke="#0A0A0A" strokeWidth="2" />
      </svg>
      <p className="-mt-1 text-[22px] font-bold leading-none text-[#FDD402]">{clamped.toFixed(1)}%</p>
      <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-[#a3a3a3]">{label}</p>
    </div>
  );
}
