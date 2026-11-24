"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Crosshair,
  Maximize,
  Minimize,
  Minus,
  PanelRightOpen,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Search,
  SkipBack,
  SkipForward,
  X,
} from "lucide-react";
import StorageSummary from "@/components/warehouse/StorageSummary";
import type { ClientColor } from "@/features/storage-map/clients";
import { enumerateAisle, stepLocation, type StepDirection } from "@/features/storage-map/data";
import type { ViewPreset } from "@/features/storage-map/layout";
import { NEIGHBORHOOD, NEIGHBORHOOD_ATTRIBUTION } from "@/features/storage-map/neighborhood";
import type { ColorMode, HighlightFilter, SlotInfo } from "@/features/storage-map/scene";
import type { AisleLayout, OccupiedSlot, WarehouseLayout, WarehouseOccupancy } from "@/features/storage-map/types";
import type { NudgeDirection, StorageMapController } from "@/features/storage-map/ui";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  layout: WarehouseLayout;
  occupancy: WarehouseOccupancy | null;
  slotColors: ReadonlyMap<string, string>;
  clientColors: ReadonlyMap<string, ClientColor>;
  /** Clients ordered by locations, largest first. */
  clientRanking: ReadonlyArray<{ client: string; locations: number }>;
  /** Warehouse totals from the catalog, for the occupancy gauge. */
  totals: { locations: number; occupied: number };
  /** Warehouse and aisle count, shown under the page title. */
  subtitle: string;
  /** Snapshot time of the location catalog. */
  captured?: string | null;
  onRefresh: () => void;
  syncing: boolean;
};

type Place = { aisle: AisleLayout; column: number; level: string };

/** The four views of the journey, from outside the building to one location. */
const STOP_VIEWS: ReadonlyArray<ViewPreset | null> = ["neighborhood", "exterior", "docks", null];
const STOP_LABELS = ["storage.stepNeighborhood", "storage.stepDocks", "storage.stepStaging", "storage.stepAisle"];
const NEXT_LABELS = ["storage.goDocks", "storage.goStaging", "storage.goAisle", "storage.backNeighborhood"];
const TOUR_TEXT = ["storage.tourText1", "storage.tourText2", "storage.tourText3", "storage.tourText4"];
const TOUR_SPEEDS = [1, 1.5, 2];

/** Most code chips drawn at once in the location picker. */
const CHIP_LIMIT = 240;
const FALLBACK_COLOR = "#8d9299";

export default function StorageMapView({
  layout,
  occupancy,
  slotColors,
  clientColors,
  clientRanking,
  totals,
  subtitle,
  captured,
  onRefresh,
  syncing,
}: Props) {
  const { t } = useTranslation();
  const hostRef = useRef<HTMLDivElement>(null);
  const mapAreaRef = useRef<HTMLDivElement>(null);
  /** Browser fullscreen on the map area. */
  const [nativeFull, setNativeFull] = useState(false);
  /** Fallback when the browser refuses fullscreen: the map covers the window. */
  const [windowFull, setWindowFull] = useState(false);
  const expanded = nativeFull || windowFull;
  const mapRef = useRef<StorageMapController | null>(null);
  const canvasLabel = t("storage.canvasLabel");

  /** Current step of the journey; null on the general and top views. */
  const [stop, setStop] = useState<number | null>(null);
  const [aisleId, setAisleId] = useState<string>("");
  const [view, setView] = useState<ViewPreset>("overview");
  const [highlight, setHighlight] = useState<HighlightFilter>("none");
  const [colorMode, setColorMode] = useState<ColorMode>("real");
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [queryError, setQueryError] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState(true);
  const [filterAisle, setFilterAisle] = useState("");
  const [filterRack, setFilterRack] = useState("");
  /** Beam letter (A, B, C…), not the pallet position (A1, A2). */
  const [filterLevel, setFilterLevel] = useState("");
  const [focusClient, setFocusClient] = useState<string | null>(null);
  const [touring, setTouring] = useState(false);
  const [tourPaused, setTourPaused] = useState(false);
  const [tourSpeed, setTourSpeed] = useState(1);
  /** The tour bar listens here so camera progress does not re-render the whole page. */
  const tourProgress = useRef<((stop: number, progress: number) => void) | null>(null);

  const slotsByCode = useMemo(() => {
    const map = new Map<string, OccupiedSlot>();
    for (const slot of occupancy?.slots ?? []) map.set(slot.code, slot);
    return map;
  }, [occupancy]);

  const slotInfo = useMemo(() => {
    const info = new Map<string, SlotInfo>();
    for (const slot of occupancy?.slots ?? []) {
      info.set(slot.code, {
        color: slotColors.get(slot.code) ?? FALLBACK_COLOR,
        skus: new Set(slot.lines.map((line) => line.sku)).size,
        quantity: slot.lines.reduce((sum, line) => sum + line.quantity, 0),
        clients: [...new Set(slot.lines.map((line) => line.client.trim()).filter(Boolean))],
      });
    }
    return info;
  }, [occupancy, slotColors]);

  const aislesById = useMemo(() => new Map(layout.aisles.map((aisle) => [aisle.id, aisle])), [layout]);
  const locations = useMemo(() => {
    const map = new Map<string, Place>();
    for (const aisle of layout.aisles) {
      for (const row of enumerateAisle(aisle)) map.set(row.code, { aisle, column: row.column, level: row.level });
    }
    return map;
  }, [layout]);

  const scopeAisle = stop === 3 && aisleId ? aislesById.get(aisleId) : undefined;
  const scopeCodes = useMemo(() => {
    const aisles = scopeAisle ? [scopeAisle] : layout.aisles;
    return aisles.flatMap((aisle) => enumerateAisle(aisle).map((row) => row.code));
  }, [layout, scopeAisle]);

  const counts = useMemo(() => {
    let occupied = 0;
    let multi = 0;
    for (const code of scopeCodes) {
      const info = slotInfo.get(code);
      if (!info) continue;
      occupied += 1;
      if (info.skus > 1) multi += 1;
    }
    return { total: scopeCodes.length, occupied, empty: scopeCodes.length - occupied, multi };
  }, [scopeCodes, slotInfo]);

  /* ----------------------------------------------------- location filter */

  const codesFor = useCallback(
    (aisle: string, rack: string, level: string): string[] => {
      const source = aisle ? [aislesById.get(aisle)].filter((item): item is AisleLayout => Boolean(item)) : layout.aisles;
      const column = rack ? Number(rack) : null;
      return source.flatMap((item) =>
        enumerateAisle(item)
          .filter((row) => (column === null || row.column === column) && (!level || row.level.charAt(0) === level))
          .map((row) => row.code),
      );
    },
    [aislesById, layout],
  );

  const filteredCodes = useMemo(
    () => codesFor(filterAisle, filterRack, filterLevel),
    [codesFor, filterAisle, filterLevel, filterRack],
  );
  const filterAisleLayout = filterAisle ? aislesById.get(filterAisle) : undefined;
  const rackOptions = useMemo(() => {
    const columns = filterAisleLayout
      ? filterAisleLayout.columns
      : Math.max(0, ...layout.aisles.map((aisle) => aisle.columns));
    return Array.from({ length: columns }, (_, index) => index + 1);
  }, [filterAisleLayout, layout]);
  const levelOptions = useMemo(() => {
    const source = filterAisleLayout ? [filterAisleLayout] : layout.aisles;
    return [...new Set(source.flatMap((aisle) => aisle.levels.map((level) => level.charAt(0))))].sort();
  }, [filterAisleLayout, layout]);

  const focusHex = focusClient ? (clientColors.get(focusClient)?.hex ?? null) : null;

  // Latest values for the mount effect, without remounting the scene on every change.
  const live = useRef({ highlight, colorMode, view, stop, aisleId, selectedCode, focusClient, focusHex });
  live.current = { highlight, colorMode, view, stop, aisleId, selectedCode, focusClient, focusHex };

  /**
   * Select a location. When it falls outside the current filter (a click on the map,
   * an arrow step), the filter follows it so the panel always agrees with the map.
   */
  const selectCode = useCallback(
    (raw: string, fly = true): boolean => {
      const code = raw.trim().toUpperCase();
      const place = locations.get(code);
      if (!place) {
        setQueryError(t("storage.locationMissing"));
        setPanelOpen(true);
        return false;
      }
      setQueryError(null);
      setSelectedCode(code);
      setQuery(code);
      setPanelOpen(true);
      setStop(3);
      setAisleId(place.aisle.id);
      setFilterAisle((current) => (current === place.aisle.id ? current : place.aisle.id));
      setFilterRack((current) => (current && Number(current) !== place.column ? String(place.column) : current));
      setFilterLevel((current) => (current && current !== place.level.charAt(0) ? place.level.charAt(0) : current));
      mapRef.current?.selectLocation(code, fly);
      return true;
    },
    [locations, t],
  );

  const clearSelection = useCallback(() => {
    setSelectedCode(null);
    setQueryError(null);
    mapRef.current?.selectLocation(null);
  }, []);

  /* --------------------------------------------------------------- views */

  const showAisle = useCallback(
    (id: string) => {
      if (!aislesById.has(id)) return;
      setStop(3);
      setAisleId(id);
      setFilterAisle(id);
      setFilterRack("");
      setFilterLevel("");
      setSelectedCode(null);
      setQuery("");
      mapRef.current?.selectLocation(null);
      mapRef.current?.showAisle(id);
    },
    [aislesById],
  );

  const showPreset = useCallback((preset: ViewPreset, nextStop: number | null) => {
    setStop(nextStop);
    setView(preset);
    setSelectedCode(null);
    setQuery("");
    mapRef.current?.selectLocation(null);
    mapRef.current?.setView(preset);
  }, []);

  const goToStop = useCallback(
    (index: number) => {
      const preset = STOP_VIEWS[index];
      if (preset) showPreset(preset, index);
      else showAisle(filterAisle || aisleId || layout.aisles[0]?.id || "");
    },
    [aisleId, filterAisle, layout, showAisle, showPreset],
  );

  /** A filter change narrows the picker; with a rack chosen it jumps to the first match. */
  const changeFilter = useCallback(
    (next: { aisle?: string; rack?: string; level?: string }) => {
      if (next.aisle !== undefined) {
        if (next.aisle) {
          showAisle(next.aisle);
        } else {
          setFilterAisle("");
          setFilterRack("");
          setFilterLevel("");
          setAisleId("");
          showPreset("overview", null);
        }
        return;
      }
      const rack = next.rack ?? filterRack;
      const level = next.level ?? filterLevel;
      setFilterRack(rack);
      setFilterLevel(level);
      const codes = codesFor(filterAisle, rack, level);
      if (selectedCode && codes.includes(selectedCode)) return;
      const first = codes[0];
      if (rack && first) {
        selectCode(first);
        return;
      }
      setSelectedCode(null);
      setQuery("");
      mapRef.current?.selectLocation(null);
    },
    [codesFor, filterAisle, filterLevel, filterRack, selectCode, selectedCode, showAisle, showPreset],
  );

  /* -------------------------------------------------------- guided tour */

  const startTour = useCallback(() => {
    const code = selectedCode ?? enumerateAisle(aislesById.get(filterAisle || aisleId) ?? layout.aisles[0]!)
      .map((row) => row.code)
      .find((item) => slotInfo.has(item)) ?? null;
    const tourAisle = (code ? locations.get(code)?.aisle.id : null) ?? filterAisle ?? aisleId;
    setTouring(true);
    setTourPaused(false);
    setTourSpeed(1);
    setPanelOpen(true);
    mapRef.current?.startGuidedTour(tourAisle || null, code, {
      onStop: (index) => setStop(index),
      onProgress: (index, progress) => tourProgress.current?.(index, progress),
      onDone: () => {
        setTouring(false);
        setTourPaused(false);
        setStop(3);
        if (code) {
          const place = locations.get(code);
          setSelectedCode(code);
          setQuery(code);
          if (place) {
            setAisleId(place.aisle.id);
            setFilterAisle(place.aisle.id);
          }
        }
      },
    });
  }, [aisleId, aislesById, filterAisle, layout, locations, selectedCode, slotInfo]);

  const exitTour = useCallback(() => {
    mapRef.current?.stopTour();
    mapRef.current?.selectLocation(null);
    setTouring(false);
    setTourPaused(false);
    setSelectedCode(null);
    setQuery("");
    const current = live.current.stop;
    const preset = current === null ? "overview" : STOP_VIEWS[current];
    if (preset) mapRef.current?.setView(preset);
    else if (current === 3) goToStop(3);
  }, [goToStop]);

  const handlers = useRef({ selectCode, showAisle });
  handlers.current = { selectCode, showAisle };

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return undefined;
    let disposed = false;
    void import("@/features/storage-map/ui").then((mod) => {
      if (disposed || !host.isConnected) return;
      const map = mod.mountStorageMap(host, canvasLabel, layout, slotInfo, {
        onSlotPick: (slot) => handlers.current.selectCode(slot.code),
        onAislePick: (id) => handlers.current.showAisle(id),
      });
      // A remount (new catalog, new occupancy) keeps what the user was looking at.
      const state = live.current;
      map.setHighlight(state.highlight);
      map.setColorMode(state.colorMode);
      map.setClientFocus(state.focusClient, state.focusHex);
      setTouring(false);
      if (state.stop === 3 && state.aisleId) map.showAisle(state.aisleId);
      else if (state.view !== "overview") map.setView(state.view);
      if (state.selectedCode) map.selectLocation(state.selectedCode, true);
      mapRef.current = map;
    });
    return () => {
      disposed = true;
      mapRef.current?.dispose();
      mapRef.current = null;
    };
  }, [canvasLabel, layout, slotInfo]);

  useEffect(() => {
    mapRef.current?.setHighlight(highlight);
  }, [highlight]);

  useEffect(() => {
    mapRef.current?.setColorMode(colorMode);
  }, [colorMode]);

  useEffect(() => {
    mapRef.current?.setClientFocus(focusClient, focusHex);
  }, [focusClient, focusHex]);

  // A refresh can drop a client; forget a focus that no longer exists.
  useEffect(() => {
    if (focusClient && !clientColors.has(focusClient)) setFocusClient(null);
  }, [clientColors, focusClient]);

  const move = useCallback(
    (direction: NudgeDirection) => {
      const place = selectedCode ? locations.get(selectedCode) : undefined;
      if (place && direction !== "in" && direction !== "out") {
        const next = stepLocation(place.aisle, place.column, place.level, direction as StepDirection);
        if (next) {
          const code = enumerateAisle(place.aisle).find(
            (row) => row.column === next.column && row.level === next.level,
          )?.code;
          if (code) selectCode(code);
        }
        return;
      }
      mapRef.current?.nudge(direction);
    },
    [locations, selectCode, selectedCode],
  );

  const stepPosition = useCallback(
    (delta: number) => {
      if (filteredCodes.length === 0) return;
      const index = selectedCode ? filteredCodes.indexOf(selectedCode) : -1;
      const next = filteredCodes[(index + delta + filteredCodes.length) % filteredCodes.length];
      if (next) selectCode(next);
    },
    [filteredCodes, selectCode, selectedCode],
  );

  useEffect(() => {
    const onChange = () => setNativeFull(document.fullscreenElement === mapAreaRef.current);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  const toggleFullscreen = useCallback(async () => {
    const area = mapAreaRef.current;
    if (!area) return;
    if (document.fullscreenElement) {
      await document.exitFullscreen().catch(() => undefined);
      return;
    }
    if (windowFull) {
      setWindowFull(false);
      return;
    }
    if (typeof area.requestFullscreen === "function") {
      try {
        await area.requestFullscreen({ navigationUI: "hide" });
        return;
      } catch {
        // Blocked (iframe, iOS Safari): fall back to covering the window.
      }
    }
    setWindowFull(true);
  }, [windowFull]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      // The browser already leaves native fullscreen on Esc.
      if (event.key === "Escape" && windowFull) {
        setWindowFull(false);
        return;
      }
      if (event.key === "Escape" && touring) {
        exitTour();
        return;
      }
      const target = event.target as HTMLElement | null;
      if (touring || (target && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName))) return;
      const keys: Record<string, NudgeDirection> = {
        ArrowLeft: "left",
        ArrowRight: "right",
        ArrowUp: "up",
        ArrowDown: "down",
        "+": "in",
        "=": "in",
        "-": "out",
      };
      const direction = keys[event.key];
      if (direction) {
        event.preventDefault();
        move(direction);
      } else if (event.key === "Escape") {
        clearSelection();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [clearSelection, exitTour, move, touring, windowFull]);

  const selectedSlot = selectedCode ? slotsByCode.get(selectedCode) : undefined;
  const selectedIndex = selectedCode ? filteredCodes.indexOf(selectedCode) : -1;
  /** Aisle whose level occupancy the summary shows. */
  const summaryAisle = filterAisle || (stop === 3 ? aisleId : "");
  const locationsTotal = totals.locations;
  const occupiedPct = locationsTotal ? (totals.occupied / locationsTotal) * 100 : 0;
  const nextStop = stop === null ? 0 : (stop + 1) % 4;
  const nextLabel = stop === null ? "storage.stepNeighborhood" : NEXT_LABELS[stop]!;
  const addressParts = NEIGHBORHOOD.address.split(",").map((part) => part.trim());
  const street = addressParts[0] ?? NEIGHBORHOOD.address;
  const city = addressParts.slice(1).join(", ");

  const detail = (() => {
    if (selectedCode) return { title: selectedCode, rows: null };
    if (stop === 0) {
      return {
        title: street,
        rows: [
          [t("storage.detailCity"), city],
          ["Suite", "100"],
          [t("storage.detailDock"), "Door 60"],
        ],
      };
    }
    if (stop === 1) {
      return {
        title: "Door 60",
        rows: [
          ["Suite", "100"],
          [t("storage.detailZone"), t("storage.detailTruckYard")],
          [t("storage.detailNext"), t("storage.detailReceiving")],
        ],
      };
    }
    if (stop === 2) {
      return {
        title: "Staging",
        rows: [
          [t("storage.detailZone"), t("storage.detailStagingZones")],
          [t("storage.detailAccess"), "Door 60"],
          [t("storage.detailNext"), `${layout.aisles.length} ${t("storage.aisles")}`],
        ],
      };
    }
    if (stop === 3 && aisleId) {
      const pct = counts.total ? (counts.occupied / counts.total) * 100 : 0;
      return {
        title: `${t("storage.captionAisle")} ${aisleId}`,
        rows: [
          [t("storage.locations"), counts.total.toLocaleString()],
          [t("storage.highlightOccupied"), counts.occupied.toLocaleString()],
          [t("storage.occupancy"), `${pct.toFixed(1)}%`],
        ],
      };
    }
    return {
      title: view === "top" ? t("storage.captionTop") : t("storage.captionOverview"),
      rows: [
        [t("storage.aisles"), layout.aisles.length.toLocaleString()],
        [t("storage.highlightOccupied"), totals.occupied.toLocaleString()],
        [t("storage.highlightEmpty"), Math.max(locationsTotal - totals.occupied, 0).toLocaleString()],
      ],
    };
  })();

  const showChips = !selectedCode && stop === 3;

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-3">
      <div
        ref={mapAreaRef}
        className={`storage-stage select-none overflow-hidden border border-ledger-rule bg-[#EDF1F5] ${
          windowFull
            ? "fixed inset-0 z-[200] rounded-none"
            : nativeFull
              ? "relative rounded-none"
              : "relative h-[calc(100dvh-8.25rem)] min-h-[640px] rounded-[6px]"
        }`}
      >
        <div ref={hostRef} className="absolute inset-0" />

        {touring ? (
          <TourOverlay
            stop={stop ?? 0}
            paused={tourPaused}
            speed={tourSpeed}
            expanded={expanded}
            listener={tourProgress}
            onExit={exitTour}
            onFullscreen={() => void toggleFullscreen()}
            onPause={() => {
              mapRef.current?.pauseTour(!tourPaused);
              setTourPaused(!tourPaused);
            }}
            onSeek={(index) => mapRef.current?.seekTourStop(index)}
            onSpeed={() => {
              const next = TOUR_SPEEDS[(TOUR_SPEEDS.indexOf(tourSpeed) + 1) % TOUR_SPEEDS.length] ?? 1;
              setTourSpeed(next);
              mapRef.current?.setTourSpeed(next);
            }}
          />
        ) : (
          <div className="pointer-events-none absolute inset-3 z-10 flex flex-col gap-3 sm:inset-4">
            {/* Command bar */}
            <div className="storage-glass pointer-events-auto shrink-0 rounded-2xl">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3.5 py-2.5">
                <div className="border-r border-[rgba(40,40,36,0.14)] pr-4 leading-tight">
                  <h1 className="text-[18px] font-bold tracking-[-0.2px] text-ledger-ink">{t("storage.title")}</h1>
                  <p className="whitespace-nowrap text-[12px] text-ledger-ink-2">{subtitle}</p>
                </div>
                <ol className="flex flex-wrap items-center" aria-label={t("storage.journeyLabel")}>
                  {STOP_LABELS.map((label, index) => {
                    const done = stop !== null && index < stop;
                    const active = stop === index;
                    return (
                      <li key={label} className="flex items-center">
                        {index > 0 ? (
                          <span className={`h-0.5 w-4 rounded xl:w-6 ${done || active ? "bg-ledger-ink" : "bg-[rgba(40,40,36,0.17)]"}`} />
                        ) : null}
                        <button
                          type="button"
                          aria-current={active ? "step" : undefined}
                          onClick={() => goToStop(index)}
                          className={`flex h-10 items-center gap-2 whitespace-nowrap rounded-full py-0 pl-1.5 pr-3 text-[13px] font-semibold transition-colors ${
                            active
                              ? "bg-quick-yellow text-quick-black shadow-[0_5px_14px_rgba(190,155,0,0.28)]"
                              : done
                                ? "text-ledger-ink hover:bg-[rgba(255,255,255,0.55)]"
                                : "text-ledger-ink-2 hover:bg-[rgba(255,255,255,0.55)]"
                          }`}
                        >
                          <span
                            className={`grid h-[26px] w-[26px] place-items-center rounded-full text-[12px] font-bold ${
                              active
                                ? "bg-[rgba(255,255,255,0.72)]"
                                : done
                                  ? "bg-[#1C1B19] text-[#F4F1E8]"
                                  : "bg-[rgba(255,255,255,0.75)] shadow-[inset_0_0_0_1px_rgba(40,40,36,0.17)]"
                            }`}
                          >
                            {done ? <Check className="h-3.5 w-3.5" strokeWidth={2.6} /> : index + 1}
                          </span>
                          {t(label)}
                        </button>
                      </li>
                    );
                  })}
                </ol>

                <div className="ml-auto flex flex-wrap items-center gap-2">
                  <form
                    className="storage-field flex h-[38px] w-48 items-center gap-2 rounded-[10px] px-3"
                    onSubmit={(event) => {
                      event.preventDefault();
                      selectCode(query);
                    }}
                  >
                    <Search className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.9} aria-hidden />
                    <input
                      value={query}
                      onChange={(event) => setQuery(event.target.value.toUpperCase())}
                      placeholder={t("storage.searchLocation")}
                      aria-label={t("storage.searchLocation")}
                      list="storage-location-codes"
                      spellCheck={false}
                      className="min-w-0 flex-1 text-[13px] font-medium outline-none"
                    />
                    <datalist id="storage-location-codes">
                      {filteredCodes.slice(0, 400).map((code) => (
                        <option key={code} value={code} />
                      ))}
                    </datalist>
                  </form>
                  <button
                    type="button"
                    onClick={startTour}
                    className="flex h-[38px] items-center gap-2 rounded-[10px] bg-[#1C1B19] px-3.5 text-[13px] font-bold text-[#FDD402] transition hover:bg-[#34332E]"
                  >
                    <Play className="h-3.5 w-3.5" strokeWidth={2.2} aria-hidden />
                    {t("storage.tour3d")}
                  </button>
                  <button
                    type="button"
                    onClick={onRefresh}
                    disabled={syncing}
                    className="flex h-[38px] items-center gap-2 rounded-[10px] bg-quick-yellow px-3.5 text-[13px] font-bold text-quick-black transition hover:bg-quick-yellow-light disabled:opacity-60"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} strokeWidth={2.2} aria-hidden />
                    {syncing ? t("storage.syncing") : t("storage.refreshShort")}
                  </button>
                  <button
                    type="button"
                    onClick={() => void toggleFullscreen()}
                    aria-pressed={expanded}
                    className="storage-field flex h-[38px] items-center gap-2 rounded-[10px] px-3 text-[13px] font-bold text-ledger-ink transition hover:bg-white"
                  >
                    {expanded ? <Minimize className="h-4 w-4" strokeWidth={1.9} /> : <Maximize className="h-4 w-4" strokeWidth={1.9} />}
                    {expanded ? `${t("storage.exitShort")} (Esc)` : t("storage.fullscreen")}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 border-t border-[rgba(40,40,36,0.09)] px-3.5 py-2">
                <ChipSelect label={t("storage.filterAisle")} value={filterAisle} onChange={(value) => changeFilter({ aisle: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {layout.aisles.map((aisle) => (
                    <option key={aisle.id} value={aisle.id}>
                      {aisle.id}
                    </option>
                  ))}
                </ChipSelect>
                <ChipSelect label={t("storage.filterRack")} value={filterRack} onChange={(value) => changeFilter({ rack: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {rackOptions.map((column) => (
                    <option key={column} value={String(column)}>
                      {String(column).padStart(2, "0")}
                    </option>
                  ))}
                </ChipSelect>
                <ChipSelect label={t("storage.filterLevel")} value={filterLevel} onChange={(value) => changeFilter({ level: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {levelOptions.map((level) => (
                    <option key={level} value={level}>
                      {level}
                    </option>
                  ))}
                </ChipSelect>
                <span className="mx-1 hidden h-6 w-px bg-[rgba(40,40,36,0.14)] md:block" />
                <ChipSelect
                  label={t("storage.highlightLabel")}
                  value={highlight}
                  onChange={(value) => setHighlight(value as HighlightFilter)}
                >
                  <option value="none">{t("storage.highlightNone")}</option>
                  <option value="empty">
                    {t("storage.highlightEmpty")} ({counts.empty.toLocaleString()})
                  </option>
                  <option value="occupied">
                    {t("storage.highlightOccupied")} ({counts.occupied.toLocaleString()})
                  </option>
                  <option value="multi">
                    {t("storage.highlightMulti")} ({counts.multi.toLocaleString()})
                  </option>
                </ChipSelect>
                <ChipSelect
                  label={t("storage.clients")}
                  value={focusClient ?? ""}
                  onChange={(value) => setFocusClient(value || null)}
                >
                  <option value="">{t("storage.filterAll")}</option>
                  {clientRanking.map((item) => (
                    <option key={item.client} value={item.client}>
                      {item.client}
                    </option>
                  ))}
                </ChipSelect>
                <ChipSelect
                  label={t("storage.viewLabel")}
                  value={view === "overview" || view === "top" ? (stop === null ? view : "") : ""}
                  onChange={(value) => {
                    if (value) showPreset(value as ViewPreset, null);
                  }}
                >
                  <option value="" hidden>
                    {t("storage.viewJourney")}
                  </option>
                  <option value="overview">{t("storage.viewOverview")}</option>
                  <option value="top">{t("storage.viewTop")}</option>
                </ChipSelect>
                <span className="mx-1 hidden h-6 w-px bg-[rgba(40,40,36,0.14)] md:block" />
                <div className="flex rounded-[9px] bg-[rgba(40,40,36,0.08)] p-[3px]" role="group" aria-label={t("storage.colorLabel")}>
                  {(["client", "real"] as const).map((item) => (
                    <button
                      key={item}
                      type="button"
                      aria-pressed={colorMode === item}
                      onClick={() => setColorMode(item)}
                      className={`h-[30px] rounded-[7px] px-3 text-[13px] font-semibold ${
                        colorMode === item
                          ? "bg-[rgba(255,255,255,0.95)] text-ledger-ink shadow-[0_1px_4px_rgba(0,0,0,0.14)]"
                          : "text-[#4A4740]"
                      }`}
                    >
                      {item === "client" ? t("storage.colorClient") : t("storage.colorReal")}
                    </button>
                  ))}
                </div>
                {captured ? (
                  <p className="ml-auto flex items-center gap-2 whitespace-nowrap text-[12.5px] font-semibold text-[#3E3B35]">
                    <span className="h-2 w-2 rounded-full bg-ledger-pos shadow-[0_0_0_4px_rgba(31,111,74,0.16)]" />
                    {t("storage.captured")} {captured}
                  </p>
                ) : null}
              </div>
            </div>

            {/* Everything over the map */}
            <div className="relative min-h-0 flex-1">
              {panelOpen ? (
                <aside className="storage-glass storage-glass-strong pointer-events-auto absolute right-0 top-0 flex max-h-[calc(100%-10rem)] w-[20rem] max-w-full flex-col overflow-hidden rounded-2xl">
                  <div className="flex shrink-0 items-start justify-between gap-2 bg-quick-yellow px-4 py-3 text-quick-black">
                    <div className="min-w-0">
                      <p className="text-[11px] font-bold uppercase tracking-[0.08em] text-[#3A3000]">{t("storage.detail")}</p>
                      <p className="truncate text-[24px] font-bold leading-tight">{detail.title}</p>
                    </div>
                    <button
                      type="button"
                      aria-label={t("storage.close")}
                      onClick={() => setPanelOpen(false)}
                      className="grid h-7 w-7 shrink-0 place-items-center rounded-md hover:bg-[rgba(255,255,255,0.5)]"
                    >
                      <X className="h-4 w-4" strokeWidth={2} />
                    </button>
                  </div>

                  <div className="min-h-0 flex-1 overflow-y-auto px-4 py-2">
                    {queryError ? <p className="py-2 text-[12px] font-medium text-ledger-neg">{queryError}</p> : null}
                    {detail.rows?.map(([label, value]) => (
                      <p key={label} className="flex justify-between gap-3 border-b border-[rgba(40,40,36,0.1)] py-2 text-[13.5px] last:border-b-0">
                        <span className="capitalize text-ledger-ink-2">{label}</span>
                        <span className="text-right font-bold text-ledger-ink">{value}</span>
                      </p>
                    ))}

                    {selectedCode ? (
                      <>
                        <p className="flex justify-between gap-3 border-b border-[rgba(40,40,36,0.1)] py-2 text-[13.5px]">
                          <span className="text-ledger-ink-2">{t("storage.status")}</span>
                          <span className={`font-bold ${selectedSlot ? "text-ledger-pos" : "text-ledger-ink-2"}`}>
                            {selectedSlot ? t("storage.statusOccupied") : t("storage.statusEmpty")}
                          </span>
                        </p>
                        <p className="flex justify-between gap-3 border-b border-[rgba(40,40,36,0.1)] py-2 text-[13.5px]">
                          <span className="text-ledger-ink-2">{t("storage.totalQuantity")}</span>
                          <span className="font-bold text-ledger-ink">
                            {(selectedSlot?.lines.reduce((sum, line) => sum + line.quantity, 0) ?? 0).toLocaleString()}
                          </span>
                        </p>
                        <ul className="space-y-2 py-2">
                          {selectedSlot?.lines.map((line, index) => (
                            <li key={`${line.sku}-${index}`} className="rounded-lg bg-[rgba(255,255,255,0.62)] p-2.5 shadow-[inset_0_0_0_1px_rgba(40,40,36,0.1)]">
                              <p className="font-mono text-[13px] font-bold text-ledger-ink">{line.sku}</p>
                              {line.description ? <p className="mt-0.5 text-[12px] text-ledger-ink-2">{line.description}</p> : null}
                              <p className="mt-1.5 flex items-center justify-between gap-2 text-[12px]">
                                <span className="flex min-w-0 items-center gap-1.5 text-ledger-ink">
                                  <span
                                    className="h-2.5 w-2.5 shrink-0 rounded-sm"
                                    style={{ backgroundColor: clientColors.get(line.client.trim())?.hex ?? FALLBACK_COLOR }}
                                  />
                                  <span className="truncate">{line.client}</span>
                                </span>
                                <span className="shrink-0 font-bold text-ledger-ink">
                                  {line.quantity.toLocaleString()} {t("storage.units")}
                                </span>
                              </p>
                            </li>
                          ))}
                        </ul>
                      </>
                    ) : null}

                    {showChips ? (
                      <>
                        <p className="pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
                          {filteredCodes.length.toLocaleString()} {t("storage.filterMatches")}
                          {filteredCodes.length > CHIP_LIMIT ? ` · ${t("storage.filterShowing")} ${CHIP_LIMIT}` : ""}
                        </p>
                        <div className="grid grid-cols-2 gap-1 pb-2">
                          {filteredCodes.slice(0, CHIP_LIMIT).map((code) => {
                            const info = slotInfo.get(code);
                            const mine = focusClient ? info?.clients.includes(focusClient) : false;
                            return (
                              <button
                                key={code}
                                type="button"
                                onClick={() => selectCode(code)}
                                className="flex items-center gap-1.5 truncate rounded-md bg-[rgba(255,255,255,0.62)] px-2 py-1 text-left font-mono text-[11.5px] font-semibold text-ledger-ink shadow-[inset_0_0_0_1px_rgba(40,40,36,0.1)] hover:bg-quick-yellow"
                              >
                                <span
                                  className="h-2 w-2 shrink-0 rounded-full"
                                  style={{ backgroundColor: mine ? (focusHex ?? "#1F6F4A") : info ? "#1F6F4A" : "#A9A498" }}
                                />
                                {code}
                              </button>
                            );
                          })}
                        </div>
                      </>
                    ) : null}
                  </div>

                  {selectedCode ? (
                    <div className="shrink-0 border-t border-[rgba(40,40,36,0.1)] px-4 py-2">
                      <p className="mb-1.5 text-center text-[11px] text-ledger-ink-2">
                        {t("storage.position")} {(selectedIndex + 1).toLocaleString()} {t("storage.of")} {filteredCodes.length.toLocaleString()}
                      </p>
                      <div className="flex gap-2">
                        <button type="button" onClick={() => stepPosition(-1)} className="storage-field flex h-9 flex-1 items-center justify-center gap-1 rounded-lg text-[12.5px] font-semibold text-ledger-ink hover:bg-white">
                          <ChevronUp className="h-4 w-4" /> {t("storage.previousShort")}
                        </button>
                        <button type="button" onClick={() => stepPosition(1)} className="storage-field flex h-9 flex-1 items-center justify-center gap-1 rounded-lg text-[12.5px] font-semibold text-ledger-ink hover:bg-white">
                          <ChevronDown className="h-4 w-4" /> {t("storage.nextShort")}
                        </button>
                      </div>
                    </div>
                  ) : null}
                </aside>
              ) : (
                <button
                  type="button"
                  onClick={() => setPanelOpen(true)}
                  className="storage-glass pointer-events-auto absolute right-0 top-0 flex h-10 items-center gap-2 rounded-xl px-3 text-[13px] font-bold text-ledger-ink"
                >
                  <PanelRightOpen className="h-4 w-4" strokeWidth={1.9} aria-hidden />
                  {t("storage.detail")}
                </button>
              )}

              {/* Legend and live indicators */}
              <div className="absolute bottom-0 left-0 hidden flex-col items-start gap-2.5 md:flex">
                {stop !== null && stop >= 2 ? <FloorLegend stop={stop} /> : null}
                <div className="storage-glass pointer-events-auto flex overflow-hidden rounded-2xl">
                  <Indicator label={t("storage.occupancy")} value={`${occupiedPct.toFixed(1)}%`} accent />
                  <Indicator label={t("storage.highlightOccupied")} value={totals.occupied.toLocaleString()} />
                  <Indicator label={t("storage.highlightEmpty")} value={Math.max(locationsTotal - totals.occupied, 0).toLocaleString()} />
                  <Indicator label={t("storage.locations")} value={locationsTotal.toLocaleString()} />
                </div>
              </div>

              <button
                type="button"
                onClick={() => goToStop(nextStop)}
                className="pointer-events-auto absolute bottom-1 left-1/2 flex h-12 -translate-x-1/2 items-center gap-3 whitespace-nowrap rounded-full bg-[rgba(253,212,2,0.94)] pl-5 pr-2 text-[14px] font-bold text-quick-black shadow-[0_10px_26px_rgba(32,36,44,0.2)] transition hover:bg-quick-yellow"
              >
                {t(nextLabel)}
                <span className="grid h-[34px] w-[34px] place-items-center rounded-full bg-[rgba(255,255,255,0.72)]">
                  <ArrowRight className="h-4 w-4" strokeWidth={2.2} aria-hidden />
                </span>
              </button>

              {/* Camera / location control */}
              <div className="storage-glass pointer-events-auto absolute bottom-0 right-0 flex items-center gap-2.5 rounded-[20px] p-2.5">
                <div
                  className="relative h-[118px] w-[118px] rounded-full bg-[rgba(255,255,255,0.55)] shadow-[inset_0_0_0_1px_rgba(40,40,36,0.1)]"
                  role="group"
                  aria-label={selectedCode ? t("storage.moveLocation") : t("storage.moveCamera")}
                >
                  <DialButton className="left-[41px] top-[3px]" label={t("storage.nudgeUp")} onClick={() => move("up")}>
                    <ChevronUp className="h-5 w-5" strokeWidth={2.2} />
                  </DialButton>
                  <DialButton className="left-[3px] top-[41px]" label={t("storage.nudgeLeft")} onClick={() => move("left")}>
                    <ChevronLeft className="h-5 w-5" strokeWidth={2.2} />
                  </DialButton>
                  <DialButton
                    className="left-[41px] top-[41px] bg-quick-yellow hover:bg-quick-yellow-light"
                    label={t("storage.overview")}
                    onClick={() => (selectedCode ? clearSelection() : showPreset("overview", null))}
                  >
                    <Crosshair className="h-4 w-4" strokeWidth={2} />
                  </DialButton>
                  <DialButton className="right-[3px] top-[41px]" label={t("storage.nudgeRight")} onClick={() => move("right")}>
                    <ChevronRight className="h-5 w-5" strokeWidth={2.2} />
                  </DialButton>
                  <DialButton className="bottom-[3px] left-[41px]" label={t("storage.nudgeDown")} onClick={() => move("down")}>
                    <ChevronDown className="h-5 w-5" strokeWidth={2.2} />
                  </DialButton>
                </div>
                <div className="flex flex-col overflow-hidden rounded-xl bg-[rgba(255,255,255,0.55)] shadow-[inset_0_0_0_1px_rgba(40,40,36,0.1)]">
                  <button type="button" aria-label={t("storage.nudgeIn")} title={t("storage.nudgeIn")} onClick={() => move("in")} className="grid h-[58px] w-10 place-items-center text-ledger-ink hover:bg-quick-yellow">
                    <Plus className="h-[18px] w-[18px]" strokeWidth={2.2} />
                  </button>
                  <button type="button" aria-label={t("storage.nudgeOut")} title={t("storage.nudgeOut")} onClick={() => move("out")} className="grid h-[58px] w-10 place-items-center border-t border-[rgba(40,40,36,0.1)] text-ledger-ink hover:bg-quick-yellow">
                    <Minus className="h-[18px] w-[18px]" strokeWidth={2.2} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Required by the OpenStreetMap license (ODbL) for the neighborhood data. */}
        <p className="pointer-events-none absolute bottom-0.5 left-1/2 z-10 -translate-x-1/2 whitespace-nowrap text-[10px] text-ledger-ink-2">
          {NEIGHBORHOOD_ATTRIBUTION}
        </p>
      </div>

      <StorageSummary
        layout={layout}
        slotInfo={slotInfo}
        totals={totals}
        clientRanking={clientRanking}
        clientColors={clientColors}
        focusClient={focusClient}
        onFocusClient={setFocusClient}
        aisleId={summaryAisle}
      />
    </div>
  );
}

function ChipSelect({
  label,
  value,
  onChange,
  children,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <label className="storage-field relative flex h-9 max-w-[15rem] items-center gap-1.5 rounded-[9px] pl-3 text-[12px] font-medium text-ledger-ink-2">
      <span className="whitespace-nowrap">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-full min-w-0 cursor-pointer appearance-none truncate pr-7 text-[13.5px] font-semibold outline-none"
      >
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute right-2 h-3.5 w-3.5 text-ledger-ink-2" strokeWidth={2} aria-hidden />
    </label>
  );
}

function Indicator({ label, value, accent }: { label: string; value: string; accent?: boolean }) {
  return (
    <div
      className={`flex flex-col border-l border-[rgba(40,40,36,0.13)] px-4 py-2.5 first:border-l-0 ${
        accent ? "bg-quick-yellow text-[#3A3000]" : "text-[#3E3B35]"
      }`}
    >
      <span className="whitespace-nowrap text-[12px] font-semibold capitalize">{label}</span>
      <span className="text-[20px] font-bold leading-tight tabular-nums text-ledger-ink">{value}</span>
    </div>
  );
}

function DialButton({
  className,
  label,
  onClick,
  children,
}: {
  className: string;
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className={`absolute grid h-9 w-9 place-items-center rounded-full text-ledger-ink transition hover:bg-quick-yellow ${className}`}
    >
      {children}
    </button>
  );
}

function FloorLegend({ stop }: { stop: number }) {
  const { t } = useTranslation();
  const rows =
    stop === 3
      ? [["#2FA35B", "storage.legendWalkway"]]
      : [
          ["#FDD402", "storage.legendStaging"],
          ["#C9CCCE", "storage.legendForklift"],
          ["#2FA35B", "storage.legendWalkway"],
          ["repeating-linear-gradient(90deg,#fff 0 3px,#2FA35B 3px 6px)", "storage.legendCrossing"],
        ];
  return (
    <div className="storage-glass pointer-events-auto grid gap-1.5 rounded-xl px-3.5 py-2.5 text-[12.5px] font-semibold text-[#26241F]">
      <p className="text-[10.5px] font-bold uppercase tracking-[0.08em] text-[#4A4740]">{t("storage.legendTitle")}</p>
      {rows.map(([color, label]) => (
        <p key={label} className="flex items-center gap-2">
          <span className="block h-3 w-6 rounded-[2px]" style={{ background: color }} />
          {t(label!)}
        </p>
      ))}
    </div>
  );
}

function TourOverlay({
  stop,
  paused,
  speed,
  expanded,
  listener,
  onExit,
  onFullscreen,
  onPause,
  onSeek,
  onSpeed,
}: {
  stop: number;
  paused: boolean;
  speed: number;
  expanded: boolean;
  listener: React.MutableRefObject<((stop: number, progress: number) => void) | null>;
  onExit: () => void;
  onFullscreen: () => void;
  onPause: () => void;
  onSeek: (stop: number) => void;
  onSpeed: () => void;
}) {
  const { t } = useTranslation();
  const bars = useRef<Array<HTMLSpanElement | null>>([]);

  // Painted directly: the camera reports progress every frame.
  useEffect(() => {
    listener.current = (current, progress) => {
      bars.current.forEach((bar, index) => {
        if (!bar) return;
        const value = index < current ? 1 : index === current ? progress : 0;
        bar.style.width = `${Math.min(100, value * 100)}%`;
      });
    };
    return () => {
      listener.current = null;
    };
  }, [listener]);

  return (
    <div className="pointer-events-none absolute inset-3 z-10 sm:inset-4">
      <div className="storage-glass pointer-events-auto absolute left-0 top-0 flex h-14 items-center gap-3 rounded-2xl px-4">
        <span className="text-[22px] font-extrabold tracking-[-0.6px] text-ledger-ink">Quick</span>
        <span className="h-6 w-px bg-quick-yellow" />
        <span className="text-[14px] font-bold text-ledger-ink">{t("storage.tour3d")}</span>
      </div>
      <div className="storage-glass pointer-events-auto absolute right-0 top-0 flex h-14 items-center gap-2 rounded-2xl px-2.5">
        <button
          type="button"
          onClick={onFullscreen}
          aria-label={expanded ? t("storage.exitFullscreen") : t("storage.fullscreen")}
          title={expanded ? t("storage.exitFullscreen") : t("storage.fullscreen")}
          className="storage-field grid h-[38px] w-[38px] place-items-center rounded-[10px] text-ledger-ink hover:bg-white"
        >
          {expanded ? <Minimize className="h-4 w-4" strokeWidth={1.9} /> : <Maximize className="h-4 w-4" strokeWidth={1.9} />}
        </button>
        <button
          type="button"
          onClick={onExit}
          className="flex h-[38px] items-center gap-2 rounded-[10px] bg-quick-yellow px-3.5 text-[13px] font-bold text-quick-black hover:bg-quick-yellow-light"
        >
          <X className="h-4 w-4" strokeWidth={2.2} aria-hidden />
          {t("storage.tourExit")}
        </button>
      </div>

      <div className="storage-glass pointer-events-auto absolute bottom-3 left-1/2 grid w-[min(70rem,100%)] -translate-x-1/2 grid-cols-[1fr_auto] items-center gap-x-6 gap-y-3 rounded-2xl px-5 py-4">
        <div className="min-w-0" aria-live="polite">
          <p className="text-[11px] font-bold uppercase tracking-[0.07em] text-ledger-mid">
            {t("storage.tour3d")} · {t("storage.tourStop")} {stop + 1} {t("storage.of")} 4
          </p>
          <h2 className="text-[19px] font-bold text-ledger-ink">{t(STOP_LABELS[stop] ?? STOP_LABELS[0]!)}</h2>
          <p className="mt-0.5 text-[14px] text-[#37342E]">{t(TOUR_TEXT[stop] ?? TOUR_TEXT[0]!)}</p>
        </div>
        <div className="flex items-center gap-2">
          <TourButton label={t("storage.tourPrev")} disabled={stop === 0} onClick={() => onSeek(stop - 1)}>
            <SkipBack className="h-[18px] w-[18px]" strokeWidth={1.9} />
          </TourButton>
          <button
            type="button"
            onClick={onPause}
            aria-label={paused ? t("storage.tourPlay") : t("storage.tourPause")}
            title={paused ? t("storage.tourPlay") : t("storage.tourPause")}
            className="grid h-[52px] w-[52px] place-items-center rounded-full bg-quick-yellow text-quick-black hover:bg-quick-yellow-light"
          >
            {paused ? <Play className="h-5 w-5" strokeWidth={2.4} /> : <Pause className="h-5 w-5" strokeWidth={2.4} />}
          </button>
          <TourButton label={t("storage.tourNext")} disabled={stop === 3} onClick={() => onSeek(stop + 1)}>
            <SkipForward className="h-[18px] w-[18px]" strokeWidth={1.9} />
          </TourButton>
          <button
            type="button"
            onClick={onSpeed}
            aria-label={t("storage.tourSpeed")}
            title={t("storage.tourSpeed")}
            className="storage-field h-[42px] min-w-[46px] rounded-[10px] px-2 text-[13px] font-bold text-ledger-ink hover:bg-white"
          >
            {speed}x
          </button>
        </div>
        <ol className="col-span-2 grid grid-cols-4 gap-2">
          {STOP_LABELS.map((label, index) => (
            <li key={label}>
              <button type="button" onClick={() => onSeek(index)} className="block w-full text-left">
                <span className="mb-1 block h-1.5 overflow-hidden rounded-[3px] bg-[rgba(40,40,36,0.16)]">
                  <span
                    ref={(node) => {
                      bars.current[index] = node;
                    }}
                    className="block h-full w-0 bg-quick-yellow shadow-[inset_0_0_0_1px_rgba(10,10,10,0.25)]"
                  />
                </span>
                <span className={`block truncate text-[12px] font-semibold ${index === stop ? "text-ledger-ink" : "text-[#4A4740]"}`}>
                  {index + 1}. {t(label)}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function TourButton({
  label,
  disabled,
  onClick,
  children,
}: {
  label: string;
  disabled: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className="storage-field grid h-[42px] w-[42px] place-items-center rounded-full text-ledger-ink hover:bg-white disabled:opacity-40"
    >
      {children}
    </button>
  );
}
