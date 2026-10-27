"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import StorageMapView from "@/components/warehouse/StorageMapView";
import {
  fetchWarehouseLocationCatalog,
  fetchWarehouseOccupancy,
  syncWarehouseLocationCatalog,
} from "@/features/storage-map/catalog";
import { clientColorMap, rankClients, slotColorMap } from "@/features/storage-map/clients";
import { layoutFromCatalog } from "@/features/storage-map/layout";
import type { WarehouseLocationCatalog, WarehouseOccupancy } from "@/features/storage-map/types";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function StoragePage() {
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
  // Ranked by locations so the biggest clients get the most recognizable colors.
  const clientTotals = useMemo(() => rankClients(occupancy?.slots ?? []), [occupancy]);
  const clientColors = useMemo(
    () => clientColorMap(clientTotals.map((item) => item.client)),
    [clientTotals],
  );
  const slotColors = useMemo(
    () => slotColorMap(occupancy?.slots ?? [], clientColors),
    [occupancy, clientColors],
  );

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [catalogResult, occupancyResult] = await Promise.allSettled([
        fetchWarehouseLocationCatalog(),
        fetchWarehouseOccupancy(),
      ]);
      if (catalogResult.status === "rejected") {
        throw catalogResult.reason;
      }
      setCatalog(catalogResult.value);
      if (occupancyResult.status === "fulfilled") {
        setOccupancy(occupancyResult.value);
      } else {
        setOccupancy(null);
        setError(
          occupancyResult.reason instanceof Error
            ? occupancyResult.reason.message
            : t("storage.occupancyError"),
        );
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

  const totalLocations = catalog?.locationCount ?? 0;
  const occupiedLocations = occupancy?.occupiedCount ?? 0;
  const occupancyPct = totalLocations ? (occupiedLocations / totalLocations) * 100 : 0;

  const captured = catalog?.capturedAt
    ? new Date(catalog.capturedAt).toLocaleString(locale === "es" ? "es-CO" : "en-US")
    : null;

  return (
    <div className="flex h-[calc(100dvh-8.5rem)] min-h-[760px] flex-col">
      <div className="shrink-0">
        <ModulePageHeader
          kicker={t("sidebar.operationalOverview")}
          title={t("storage.title")}
          subtitle={t("storage.subtitle")}
          aside={
            <button
              type="button"
              onClick={() => void refresh()}
              disabled={syncing}
              className="rounded-md bg-quick-yellow px-3 py-2 text-xs font-semibold uppercase tracking-wide text-quick-black disabled:opacity-60"
            >
              {syncing ? t("storage.syncing") : t("storage.sync")}
            </button>
          }
        />
      </div>

      {error && layout ? (
        <p className="mb-2 shrink-0 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[12px] text-red-700">{error}</p>
      ) : null}
      <div className="flex min-h-0 flex-1">
        {layout && catalog ? (
          <StorageMapView
            layout={layout}
            occupancy={occupancy}
            slotColors={slotColors}
            clientColors={clientColors}
            clientRanking={clientTotals}
            totals={{ locations: totalLocations, occupied: occupiedLocations }}
            footnote={`${t("storage.warehouse")} ${catalog.warehouseId} · ${catalog.aisles.length} ${t("storage.aisles")} · ${catalog.rackLocationCount.toLocaleString()} ${t("storage.locations")}${captured ? ` · ${t("storage.captured")} ${captured}` : ""}`}
          />
        ) : (
          <div className="flex min-h-0 min-w-0 flex-1 items-center justify-center rounded-xl border border-ledger-rule bg-[#1a222d] px-6 text-center text-sm text-white/70">
            {loading ? t("storage.loading") : error ?? t("storage.empty")}
          </div>
        )}

      </div>
    </div>
  );
}
