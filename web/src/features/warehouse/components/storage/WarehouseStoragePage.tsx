"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Boxes, PackageOpen, Users, Warehouse } from "lucide-react";
import { StorageMapStage } from "@/features/storage-map/components/StorageMapStage";
import {
  fetchWarehouseLocationCatalog,
  fetchWarehouseOccupancy,
  syncWarehouseLocationCatalog,
} from "@/features/storage-map/catalog";
import { clientColorMap, rankClients, slotColorMap } from "@/features/storage-map/clients";
import { layoutFromCatalog } from "@/features/storage-map/layout";
import type { OccupiedSlot, WarehouseLocationCatalog, WarehouseOccupancy } from "@/features/storage-map/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { KpiCard, KpiCardSkeleton } from "@/shared/ui/kpi-card";
import { PageHeader } from "@/shared/ui/page-header";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";

export function WarehouseStoragePage() {
  const { t, locale } = useTranslation();
  const [catalog, setCatalog] = useState<WarehouseLocationCatalog | null>(null);
  const [occupancy, setOccupancy] = useState<WarehouseOccupancy | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const layout = useMemo(
    () => (catalog && catalog.aisles.length > 0 ? layoutFromCatalog(catalog.aisles) : null),
    [catalog],
  );
  const clientTotals = useMemo(() => rankClients(occupancy?.slots ?? []), [occupancy]);
  const clientColors = useMemo(() => clientColorMap(clientTotals.map((item) => item.client)), [clientTotals]);
  const slotColors = useMemo(() => slotColorMap(occupancy?.slots ?? [], clientColors), [occupancy, clientColors]);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [catalogResult, occupancyResult] = await Promise.allSettled([
        fetchWarehouseLocationCatalog(),
        fetchWarehouseOccupancy(),
      ]);
      if (catalogResult.status === "rejected") throw catalogResult.reason;
      setCatalog(catalogResult.value);
      if (occupancyResult.status === "fulfilled") setOccupancy(occupancyResult.value);
      else {
        setOccupancy(null);
        setError(occupancyResult.reason instanceof Error ? occupancyResult.reason.message : t("storage.occupancyError"));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t("storage.syncError"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const refresh = useCallback(async () => {
    setSyncing(true);
    setError(null);
    try {
      setCatalog(await syncWarehouseLocationCatalog());
      setOccupancy(await fetchWarehouseOccupancy());
    } catch (err) {
      setError(err instanceof Error ? err.message : t("storage.syncError"));
    } finally {
      setSyncing(false);
    }
  }, [t]);

  const number = (value: number) => value.toLocaleString(locale === "es" ? "es-ES" : "en-US");
  const locations = catalog?.locationCount ?? 0;
  const occupied = occupancy?.occupiedCount ?? 0;
  const free = Math.max(locations - occupied, 0);
  const occupancyPct = locations ? (occupied / locations) * 100 : 0;
  const captured = catalog?.capturedAt ? formatCaptured(catalog.capturedAt, locale) : null;

  return (
    <div data-theme="cabina" className="-m-3 min-h-full bg-cabina-bg p-4 font-plex text-cabina-t1 sm:-m-5 sm:p-5 lg:-m-6 lg:p-6">
      <PageHeader
        title={t("storage.title")}
        subtitle={t("storage.subtitle")}
        dataAsOfLabel={captured ? t("storage.captured") : undefined}
        dataAsOf={captured ?? undefined}
      />
      {loading && !layout ? (
        <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-hidden>
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
          <KpiCardSkeleton />
        </div>
      ) : null}
      {layout && catalog ? (
        <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            highlighted
            icon={Warehouse}
            label={t("storage.occupancyPct")}
            value={`${occupancyPct.toFixed(1)}%`}
            footnote={`${number(occupied)} / ${number(locations)}`}
          />
          <KpiCard icon={PackageOpen} label={t("storage.kpiFree")} value={number(free)} footnote={t("storage.ofWarehouse")} />
          <KpiCard icon={Boxes} label={t("storage.highlightMulti")} value={number(countMulti(occupancy?.slots ?? []))} footnote={t("storage.locations")} />
          <KpiCard icon={Users} label={t("storage.clients")} value={number(clientTotals.length)} footnote={t("storage.clientLocations")} />
        </div>
      ) : null}
      {error && layout ? (
        <p className="cabina-error mb-3 rounded-lg border px-3 py-2 text-[13px]" role="alert">{error}</p>
      ) : null}
      {layout && catalog ? (
        <StorageMapStage
          layout={layout}
          occupancy={occupancy}
          slotColors={slotColors}
          clientColors={clientColors}
          clientRanking={clientTotals}
          totals={{ locations, occupied }}
          warehouseLabel={`${t("storage.warehouse")} ${catalog.warehouseId}`}
          captured={captured}
          onRefresh={() => void refresh()}
          syncing={syncing}
        />
      ) : loading ? (
        <BlockSkeleton />
      ) : (
        <ErrorState
          title={error ?? t("storage.empty")}
          detail={t("storage.empty")}
          retryLabel={syncing ? t("storage.syncing") : t("storage.sync")}
          onRetry={() => void refresh()}
        />
      )}
    </div>
  );
}

function countMulti(slots: readonly OccupiedSlot[]): number {
  let multi = 0;
  for (const slot of slots) {
    const skus = new Set(slot.lines.map((line) => line.sku));
    if (skus.size > 1) multi += 1;
  }
  return multi;
}

function formatCaptured(value: string, locale: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const loc = locale === "es" ? "es-ES" : "en-US";
  const day = new Intl.DateTimeFormat(loc, { month: "short", day: "numeric", year: "numeric", timeZone: "America/New_York" }).format(date);
  const time = new Intl.DateTimeFormat(loc, {
    hour: "numeric",
    minute: "2-digit",
    hour12: locale !== "es",
    timeZone: "America/New_York",
  }).format(date);
  return `${day}, ${time}`;
}
