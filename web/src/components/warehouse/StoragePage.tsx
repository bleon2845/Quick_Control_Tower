"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ModulePageHeader from "@/components/platform/ModulePageHeader";
import {
  fetchWarehouseLocationCatalog,
  fetchWarehouseOccupancy,
  syncWarehouseLocationCatalog,
} from "@/features/storage-map/catalog";
import { layoutFromCatalog } from "@/features/storage-map/layout";
import type { StorageMapController } from "@/features/storage-map/ui";
import type {
  AisleOccupancy,
  CatalogAisle,
  OccupiedSlot,
  WarehouseLocationCatalog,
  WarehouseOccupancy,
} from "@/features/storage-map/types";
import { useTranslation } from "@/i18n/LanguageProvider";

export default function StoragePage() {
  const { t, locale } = useTranslation();
  const hostRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<StorageMapController | null>(null);
  const canvasLabel = t("storage.canvasLabel");
  const [catalog, setCatalog] = useState<WarehouseLocationCatalog | null>(null);
  const [occupancy, setOccupancy] = useState<WarehouseOccupancy | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aisleQuery, setAisleQuery] = useState("");
  const [activeAisleId, setActiveAisleId] = useState<string | null>(null);
  const [aisleError, setAisleError] = useState<string | null>(null);
  const [selectedCode, setSelectedCode] = useState<string | null>(null);

  const layout = useMemo(
    () => (catalog && catalog.aisles.length > 0 ? layoutFromCatalog(catalog.aisles) : null),
    [catalog],
  );
  const occupiedCodes = useMemo(
    () => new Set(occupancy?.slots.map((slot) => slot.code) ?? []),
    [occupancy],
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

  useEffect(() => {
    const host = hostRef.current;
    if (!host || !layout) return undefined;
    let disposed = false;

    void import("@/features/storage-map/ui").then((mod) => {
      if (disposed || !host.isConnected) return;
      mapRef.current = mod.mountStorageMap(host, canvasLabel, layout, occupiedCodes, {
        onAisleSelect: (aisleId) => {
          setActiveAisleId(aisleId);
          setAisleQuery(aisleId);
          setAisleError(null);
          setSelectedCode(null);
        },
        onSlotSelect: (slot) => {
          setActiveAisleId(slot.aisleId);
          setAisleQuery(slot.aisleId);
          setAisleError(null);
          setSelectedCode(slot.code);
        },
      });
    });

    return () => {
      disposed = true;
      mapRef.current?.dispose();
      mapRef.current = null;
    };
  }, [canvasLabel, layout, occupiedCodes]);

  const enterAisle = useCallback(
    (rawId: string) => {
      const aisleId = rawId.trim().toUpperCase();
      if (!aisleId || !layout) return;
      const known = layout.aisles.some((aisle) => aisle.id === aisleId);
      if (!known) {
        setAisleError(t("storage.aisleMissing"));
        return;
      }
      mapRef.current?.focusAisle(aisleId);
      setAisleError(null);
      setActiveAisleId(aisleId);
      setAisleQuery(aisleId);
      setSelectedCode(null);
    },
    [layout, t],
  );

  const showOverview = useCallback(() => {
    mapRef.current?.focusAisle(null);
    setActiveAisleId(null);
    setAisleQuery("");
    setAisleError(null);
    setSelectedCode(null);
  }, []);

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

  const captured = catalog?.capturedAt
    ? new Date(catalog.capturedAt).toLocaleString(locale === "es" ? "es-CO" : "en-US")
    : null;
  const activeAisle: CatalogAisle | undefined = catalog?.aisles.find((aisle) => aisle.id === activeAisleId);
  const aisleStats: AisleOccupancy | undefined = occupancy?.aisles.find((aisle) => aisle.id === activeAisleId);
  const selectedSlot: OccupiedSlot | undefined = occupancy?.slots.find((slot) => slot.code === selectedCode);

  return (
    <div className="flex h-[calc(100dvh-8.5rem)] min-h-[560px] flex-col">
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

      <div className="relative min-h-0 flex-1 select-none overflow-hidden rounded-xl border border-ledger-rule bg-[#e4e2dc]">
        <div ref={hostRef} className="absolute inset-0" />

        {layout && catalog ? (
          <form
            className="pointer-events-auto absolute left-1/2 top-3 z-10 flex w-[min(100%-1.5rem,28rem)] -translate-x-1/2 flex-wrap items-center gap-2 rounded-lg border border-black/10 bg-white/95 px-3 py-2"
            onSubmit={(event) => {
              event.preventDefault();
              enterAisle(aisleQuery);
            }}
          >
            <label htmlFor="storage-aisle" className="text-[11px] font-semibold uppercase tracking-wide text-[#5C5850]">
              {t("storage.aislePicker")}
            </label>
            <input
              id="storage-aisle"
              list="storage-aisle-options"
              value={aisleQuery}
              onChange={(event) => {
                setAisleQuery(event.target.value.toUpperCase());
                setAisleError(null);
              }}
              placeholder={t("storage.aislePlaceholder")}
              autoComplete="off"
              className="min-w-0 flex-1 rounded-md border border-black/10 bg-white px-2 py-1.5 text-sm text-[#1C1B19] outline-none focus:border-quick-yellow"
            />
            <datalist id="storage-aisle-options">
              {catalog.aisles.map((aisle) => (
                <option key={aisle.id} value={aisle.id} />
              ))}
            </datalist>
            <button
              type="submit"
              className="rounded-md bg-quick-yellow px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-quick-black"
            >
              {t("storage.enterAisle")}
            </button>
            {activeAisleId ? (
              <button
                type="button"
                onClick={showOverview}
                className="rounded-md border border-black/10 px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[#1C1B19]"
              >
                {t("storage.overview")}
              </button>
            ) : null}
            {aisleError ? <p className="basis-full text-[12px] text-red-700">{aisleError}</p> : null}
          </form>
        ) : null}

        {layout && catalog ? (
          <p className="pointer-events-none absolute left-3 top-20 rounded-lg border border-black/10 bg-white/90 px-3 py-2 text-[#1C1B19]">
            <span className="font-serif text-[18px] leading-none">
              {t("storage.warehouse")} {catalog.warehouseId}
            </span>
            <span className="mt-1 block text-[12px] text-[#5C5850]">
              {catalog.aisles.length} {t("storage.aisles")} · {catalog.rackLocationCount.toLocaleString()}{" "}
              {t("storage.locations")}
            </span>
            {captured ? (
              <span className="mt-1 block text-[12px] text-[#5C5850]">
                {t("storage.captured")} {captured}
              </span>
            ) : null}
          </p>
        ) : (
          <div className="absolute inset-0 flex items-center justify-center px-6 text-center text-sm text-[#5C5850]">
            {loading ? t("storage.loading") : error ?? t("storage.empty")}
          </div>
        )}

        {error && layout ? (
          <p className="pointer-events-none absolute right-3 top-3 max-w-sm rounded-lg border border-red-200 bg-white/95 px-3 py-2 text-[12px] text-red-700">
            {error}
          </p>
        ) : null}

        <p className="pointer-events-none absolute bottom-3 left-3 max-w-sm rounded-lg border border-black/10 bg-white/90 px-3 py-2 text-[12px] text-[#1C1B19]">
          {aisleStats ? (
            <>
              <span className="font-serif text-[16px] leading-none">{aisleStats.id}</span>
              <span className="mt-1 block text-[#5C5850]">
                {aisleStats.occupied.toLocaleString()} / {aisleStats.locations.toLocaleString()} {t("storage.withMaterial")} ·{" "}
                {aisleStats.occupancyPct}%
              </span>
            </>
          ) : activeAisle ? (
            <span className="font-serif text-[16px] leading-none">{activeAisle.id}</span>
          ) : (
            t("storage.layoutNote")
          )}
        </p>

        {activeAisleId ? (
          <aside className="pointer-events-auto absolute bottom-3 right-3 top-20 z-10 w-72 overflow-y-auto rounded-lg border border-black/10 bg-white/95 px-3 py-3 text-[12px] text-[#1C1B19]">
            {selectedCode ? (
              <div className="mb-3 border-b border-black/10 pb-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-serif text-[22px] leading-none">{selectedCode}</p>
                  <button
                    type="button"
                    onClick={() => setSelectedCode(null)}
                    className="text-[11px] uppercase tracking-wide text-[#5C5850]"
                  >
                    {t("storage.close")}
                  </button>
                </div>
                <p className="mt-2 text-[#5C5850]">
                  {selectedSlot ? t("storage.withMaterial") : t("storage.emptySlot")}
                </p>
                {selectedSlot?.lines.slice(0, 8).map((line, index) => (
                  <p key={`${line.sku}-${index}`} className="mt-2">
                    <span className="font-semibold">{line.client}</span>
                    <span className="mt-0.5 block text-[#5C5850]">
                      {line.sku}
                      {line.description ? ` · ${line.description}` : ""} · {line.quantity} {t("storage.units")}
                    </span>
                  </p>
                ))}
              </div>
            ) : null}

            {aisleStats ? (
              <>
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[#5C5850]">{t("storage.levels")}</p>
                <ul className="mt-1 space-y-1">
                  {aisleStats.levels.map((level) => (
                    <li key={level.level} className="flex justify-between gap-3">
                      <span>{level.level}</span>
                      <span className="text-[#5C5850]">
                        {level.occupied}/{level.locations} · {level.pct}%
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-[#5C5850]">
                  {t("storage.clients")}
                </p>
                {aisleStats.clients.length === 0 ? (
                  <p className="mt-1 text-[#5C5850]">{t("storage.emptySlot")}</p>
                ) : (
                  <ul className="mt-1 space-y-1">
                    {aisleStats.clients.map((client) => (
                      <li key={client.client} className="flex justify-between gap-3">
                        <span className="min-w-0 truncate">{client.client}</span>
                        <span className="shrink-0 text-[#5C5850]">
                          {client.locations} · {client.pct}%
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            ) : null}
          </aside>
        ) : null}
      </div>
    </div>
  );
}
