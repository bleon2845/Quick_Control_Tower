"use client";

import { useMemo } from "react";
import type { ClientColor } from "@/features/storage-map/clients";
import { enumerateAisle } from "@/features/storage-map/data";
import type { SlotInfo } from "@/features/storage-map/scene";
import type { WarehouseLayout } from "@/features/storage-map/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { ChartCard } from "@/shared/ui/chart-card";
import { EmptyState } from "@/shared/ui/state-message";
import { SectionTitle } from "@/shared/ui/section-title";

type Props = {
  layout: WarehouseLayout;
  slotInfo: ReadonlyMap<string, SlotInfo>;
  clientRanking: ReadonlyArray<{ client: string; locations: number }>;
  clientColors: ReadonlyMap<string, ClientColor>;
  focusClient: string | null;
  onFocusClient: (client: string | null) => void;
  aisleId: string;
};

type Share = { id: string; total: number; occupied: number; pct: number };

function share(id: string, total: number, occupied: number): Share {
  return { id, total, occupied, pct: total ? (occupied / total) * 100 : 0 };
}

function busiest(rows: readonly Share[]): Share | undefined {
  return [...rows].sort((a, b) => b.pct - a.pct || b.occupied - a.occupied)[0];
}

export function StorageInsights({
  layout,
  slotInfo,
  clientRanking,
  clientColors,
  focusClient,
  onFocusClient,
  aisleId,
}: Props) {
  const { t, locale } = useTranslation();
  const number = (value: number) => value.toLocaleString(locale === "es" ? "es-ES" : "en-US");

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
      warehouseLevels,
      levelsByAisle: new Map([...aisleLevels.entries()].map(([id, map]) => [id, toShares(map)])),
      topAisle: busiest(aisles),
      topLevel: busiest(warehouseLevels),
    };
  }, [layout, slotInfo]);

  const levelRows = (aisleId && stats.levelsByAisle.get(aisleId)) || stats.warehouseLevels;
  const maxClient = Math.max(...clientRanking.map((item) => item.locations), 1);

  return (
    <section className="mt-4" aria-label={t("storage.levelOccupancy")}>
      <SectionTitle
        title={t("storage.levelOccupancy")}
        count={aisleId ? `${t("storage.captionAisle")} ${aisleId}` : t("storage.tourScopeAll")}
      />
      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(16rem,0.8fr)]">
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat label={t("storage.kpiTopAisle")} value={stats.topAisle?.id ?? ""} detail={stats.topAisle ? `${stats.topAisle.pct.toFixed(1)}%` : ""} mono />
          <Stat label={t("storage.kpiTopLevel")} value={stats.topLevel?.id ?? ""} detail={stats.topLevel ? `${stats.topLevel.pct.toFixed(1)}%` : ""} mono />
        </div>
        <ChartCard
          title={t("storage.levelOccupancy")}
          categories={levelRows.map((row) => row.id)}
          series={[{ name: t("storage.occupancyPct"), kind: "bar", role: "primary", data: levelRows.map((row) => Number(row.pct.toFixed(1))) }]}
          state={levelRows.length === 0 ? "empty" : "ready"}
          emptyTitle={t("storage.emptySlot")}
          emptyDetail={t("storage.empty")}
        />
        <div className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
          <header className="flex h-12 items-center justify-between gap-3 border-b border-cabina-b1 px-4">
            <h3 className="text-[13.5px] font-semibold text-cabina-t1">{t("storage.clientLocations")}</h3>
            {focusClient ? (
              <button type="button" onClick={() => onFocusClient(null)} className={`text-[12px] font-medium text-cabina-t2 ${cabinaFocus}`}>
                {t("storage.clientFocusClear")}
              </button>
            ) : null}
          </header>
          {clientRanking.length === 0 ? (
            <EmptyState title={t("storage.emptySlot")} detail={t("storage.clientFocusHint")} />
          ) : (
            <ul className="max-h-60 overflow-auto p-2">
              {clientRanking.map((client) => {
                const active = focusClient === client.client;
                const color = clientColors.get(client.client)?.hex;
                return (
                  <li key={client.client}>
                    <button
                      type="button"
                      aria-pressed={active}
                      onClick={() => onFocusClient(active ? null : client.client)}
                      className={`grid w-full grid-cols-[10px_minmax(0,1fr)_72px_auto] items-center gap-2 rounded-lg px-2 py-1.5 text-left text-[13px] ${cabinaFocus} ${
                        active ? "bg-cabina-y-soft" : "hover:bg-cabina-s2"
                      } ${focusClient && !active ? "opacity-50" : ""}`}
                    >
                      <span className="h-2.5 w-2.5 rounded-[2px]" style={color ? { backgroundColor: color } : undefined} />
                      <span className="truncate text-cabina-t1">{client.client}</span>
                      <span className="block h-1.5 overflow-hidden rounded-[2px] bg-cabina-s3">
                        <span className="block h-full" style={{ width: `${Math.max(1.5, (client.locations / maxClient) * 100)}%`, backgroundColor: color }} />
                      </span>
                      <span className="text-right font-semibold tabular-nums text-cabina-t1">{number(client.locations)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}

function Stat({ label, value, detail, mono }: { label: string; value: string; detail: string; mono?: boolean }) {
  return (
    <article className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-4 shadow-card">
      <p className="text-[12.5px] font-medium text-cabina-t2">{label}</p>
      <p className={`mt-2 text-[22px] font-semibold text-cabina-t1 ${mono ? "font-mono" : ""}`}>{value}</p>
      <p className="mt-1 text-[13px] font-semibold tabular-nums text-cabina-t2">{detail}</p>
    </article>
  );
}
