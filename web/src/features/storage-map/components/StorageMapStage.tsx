"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type MutableRefObject, type ReactNode } from "react";
import {
  ArrowRight,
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
import { StorageInsights } from "@/features/storage-map/components/StorageInsights";
import type { ClientColor } from "@/features/storage-map/clients";
import { enumerateAisle, stepLocation, type StepDirection } from "@/features/storage-map/data";
import type { ViewPreset } from "@/features/storage-map/layout";
import { NEIGHBORHOOD, NEIGHBORHOOD_ATTRIBUTION } from "@/features/storage-map/neighborhood";
import type { ColorMode, HighlightFilter, SlotInfo, SlotSelection } from "@/features/storage-map/scene";
import type { AisleLayout, OccupiedSlot, WarehouseLayout, WarehouseOccupancy } from "@/features/storage-map/types";
import type { NudgeDirection, StorageMapController } from "@/features/storage-map/ui";
import { useTranslation } from "@/i18n/LanguageProvider";
import { Button } from "@/shared/ui/button";
import { Chip } from "@/shared/ui/chip";
import { DetailPanel } from "@/shared/ui/detail-panel";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import { SegmentedControl } from "@/shared/ui/segmented-control";
import { StatusBadge } from "@/shared/ui/status-badge";

type Props = {
  layout: WarehouseLayout;
  occupancy: WarehouseOccupancy | null;
  slotColors: ReadonlyMap<string, string>;
  clientColors: ReadonlyMap<string, ClientColor>;
  clientRanking: ReadonlyArray<{ client: string; locations: number }>;
  totals: { occupied: number | null; free: number | null };
  captured?: string | null;
  warehouseLabel: string;
  onRefresh: () => void;
  syncing: boolean;
};

type Place = { aisle: AisleLayout; column: number; level: string };
type TipSink = (slot: SlotSelection | null, x: number, y: number) => void;

const STOP_VIEWS: ReadonlyArray<ViewPreset | null> = ["neighborhood", "exterior", "docks", null];
const STOP_LABELS = ["storage.stepNeighborhood", "storage.stepDocks", "storage.stepStaging", "storage.stepAisle"];
const NEXT_LABELS = ["storage.goDocks", "storage.goStaging", "storage.goAisle", "storage.backNeighborhood"];
const TOUR_TEXT = ["storage.tourText1", "storage.tourText2", "storage.tourText3", "storage.tourText4"];
const TOUR_SPEEDS = [1, 1.5, 2];
const CHIP_LIMIT = 240;
const FALLBACK_COLOR = "#8d9299";
const CARD = "rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card";

export function StorageMapStage(props: Props) {
  const { t, locale } = useTranslation();
  const number = useCallback((value: number) => value.toLocaleString(locale === "es" ? "es-ES" : "en-US"), [locale]);
  const {
    layout,
    occupancy,
    slotColors,
    clientColors,
    clientRanking,
    totals,
    captured,
    warehouseLabel,
    onRefresh,
    syncing,
  } = props;

  const hostRef = useRef<HTMLDivElement>(null);
  const mapAreaRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<StorageMapController | null>(null);
  const tipSink = useRef<TipSink | null>(null);
  const tourProgress = useRef<((stop: number, progress: number) => void) | null>(null);
  const [nativeFull, setNativeFull] = useState(false);
  const [windowFull, setWindowFull] = useState(false);
  const expanded = nativeFull || windowFull;
  const [stop, setStop] = useState<number | null>(null);
  const [aisleId, setAisleId] = useState("");
  const [view, setView] = useState<ViewPreset>("overview");
  const [highlight, setHighlight] = useState<HighlightFilter>("none");
  const [colorMode, setColorMode] = useState<ColorMode>("real");
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [queryError, setQueryError] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState(true);
  const [filterAisle, setFilterAisle] = useState("");
  const [filterRack, setFilterRack] = useState("");
  const [filterLevel, setFilterLevel] = useState("");
  const [focusClient, setFocusClient] = useState<string | null>(null);
  const [touring, setTouring] = useState(false);
  const [tourPaused, setTourPaused] = useState(false);
  const [tourSpeed, setTourSpeed] = useState(1);
  const [filtersOpen, setFiltersOpen] = useState(false);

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
        multi: slot.multiSku === true,
        quantity: slot.lines.reduce((sum, line) => sum + line.quantity, 0),
        clients: [...new Set(slot.lines.map((line) => line.client.trim()).filter(Boolean))],
      });
    }
    return info;
  }, [occupancy, slotColors]);
  const slotInfoRef = useRef(slotInfo);
  slotInfoRef.current = slotInfo;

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
      if (info.multi) multi += 1;
    }
    return { total: scopeCodes.length, occupied, empty: scopeCodes.length - occupied, multi };
  }, [scopeCodes, slotInfo]);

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
  const filteredCodes = useMemo(() => codesFor(filterAisle, filterRack, filterLevel), [codesFor, filterAisle, filterLevel, filterRack]);
  const filterAisleLayout = filterAisle ? aislesById.get(filterAisle) : undefined;
  const rackOptions = useMemo(() => {
    const columns = filterAisleLayout ? filterAisleLayout.columns : Math.max(0, ...layout.aisles.map((aisle) => aisle.columns));
    return Array.from({ length: columns }, (_, index) => index + 1);
  }, [filterAisleLayout, layout]);
  const levelOptions = useMemo(() => {
    const source = filterAisleLayout ? [filterAisleLayout] : layout.aisles;
    return [...new Set(source.flatMap((aisle) => aisle.levels.map((level) => level.charAt(0))))].sort();
  }, [filterAisleLayout, layout]);
  const focusHex = focusClient ? (clientColors.get(focusClient)?.hex ?? null) : null;

  const live = useRef({ highlight, colorMode, view, stop, aisleId, selectedCode, focusClient, focusHex });
  live.current = { highlight, colorMode, view, stop, aisleId, selectedCode, focusClient, focusHex };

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
  const changeFilter = useCallback(
    (next: { aisle?: string; rack?: string; level?: string }) => {
      if (next.aisle !== undefined) {
        if (next.aisle) showAisle(next.aisle);
        else {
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

  const startTour = useCallback(() => {
    const code =
      selectedCode ??
      enumerateAisle(aislesById.get(filterAisle || aisleId) ?? layout.aisles[0]!)
        .map((row) => row.code)
        .find((item) => slotInfo.has(item)) ??
      null;
    const tourAisle = (code ? locations.get(code)?.aisle.id : null) ?? filterAisle ?? aisleId;
    setTouring(true);
    setTourPaused(false);
    setTourSpeed(1);
    setPanelOpen(true);
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    mapRef.current?.startGuidedTour(
      tourAisle || null,
      code,
      {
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
      },
      { reducedMotion },
    );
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
  const canvasLabel = t("storage.canvasLabel");

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return undefined;
    let disposed = false;
    let detachMove: (() => void) | null = null;
    void import("@/features/storage-map/ui").then((mod) => {
      if (disposed || !host.isConnected) return;
      const map = mod.mountStorageMap(host, canvasLabel, layout, slotInfo, {
        onSlotPick: (slot) => handlers.current.selectCode(slot.code),
        onAislePick: (id) => handlers.current.showAisle(id),
      });
      const state = live.current;
      map.setHighlight(state.highlight);
      map.setColorMode(state.colorMode);
      map.setClientFocus(state.focusClient, state.focusHex);
      setTouring(false);
      if (state.stop === 3 && state.aisleId) map.showAisle(state.aisleId);
      else if (state.view !== "overview") map.setView(state.view);
      if (state.selectedCode) map.selectLocation(state.selectedCode, true);
      mapRef.current = map;
      const onMove = (event: PointerEvent) => {
        if (!(event.target instanceof HTMLCanvasElement)) {
          tipSink.current?.(null, 0, 0);
          return;
        }
        tipSink.current?.(map.pickAt(event.clientX, event.clientY), event.clientX, event.clientY);
      };
      const onLeave = () => tipSink.current?.(null, 0, 0);
      host.addEventListener("pointermove", onMove);
      host.addEventListener("pointerleave", onLeave);
      detachMove = () => {
        host.removeEventListener("pointermove", onMove);
        host.removeEventListener("pointerleave", onLeave);
      };
    });
    return () => {
      disposed = true;
      detachMove?.();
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
  useEffect(() => {
    if (focusClient && !clientColors.has(focusClient)) setFocusClient(null);
  }, [clientColors, focusClient]);

  const move = useCallback(
    (direction: NudgeDirection) => {
      const place = selectedCode ? locations.get(selectedCode) : undefined;
      if (place && direction !== "in" && direction !== "out") {
        const next = stepLocation(place.aisle, place.column, place.level, direction as StepDirection);
        if (next) {
          const code = enumerateAisle(place.aisle).find((row) => row.column === next.column && row.level === next.level)?.code;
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
        // Blocked: cover the window instead.
      }
    }
    setWindowFull(true);
  }, [windowFull]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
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
  const summaryAisle = filterAisle || (stop === 3 ? aisleId : "");
  const nextStop = stop === null ? 0 : (stop + 1) % 4;
  const nextLabel = stop === null ? "storage.stepNeighborhood" : NEXT_LABELS[stop]!;
  const addressParts = NEIGHBORHOOD.address.split(",").map((part) => part.trim());
  const street = addressParts[0] ?? NEIGHBORHOOD.address;
  const city = addressParts.slice(1).join(", ");
  const door = t("storage.doorName");
  const showChips = !selectedCode && stop === 3;

  const detail = (() => {
    if (selectedCode) return { title: selectedCode, mono: true, rows: null as Array<[string, string]> | null };
    if (stop === 0) {
      return {
        title: street,
        mono: false,
        rows: [
          [t("storage.detailCity"), city],
          [t("storage.detailSuite"), t("storage.suiteNumber")],
          [t("storage.detailDock"), door],
        ],
      };
    }
    if (stop === 1) {
      return {
        title: door,
        mono: false,
        rows: [
          [t("storage.detailSuite"), t("storage.suiteNumber")],
          [t("storage.detailZone"), t("storage.detailTruckYard")],
          [t("storage.detailNext"), t("storage.detailReceiving")],
        ],
      };
    }
    if (stop === 2) {
      return {
        title: t("storage.stagingTitle"),
        mono: false,
        rows: [
          [t("storage.detailZone"), t("storage.detailStagingZones")],
          [t("storage.detailAccess"), door],
          [t("storage.detailNext"), `${layout.aisles.length} ${t("storage.aisles")}`],
        ],
      };
    }
    if (stop === 3 && aisleId) {
      const aisle = occupancy?.aisles.find((item) => item.id === aisleId);
      const pct = aisle?.occupancyPct;
      return {
        title: `${t("storage.captionAisle")} ${aisleId}`,
        mono: true,
        rows: [
          [t("storage.locations"), aisle ? number(aisle.locations) : "—"],
          [t("storage.highlightOccupied"), aisle ? number(aisle.occupied) : "—"],
          [t("storage.occupancy"), pct == null ? "—" : `${pct.toFixed(1)}%`],
        ],
      };
    }
    return {
      title: view === "top" ? t("storage.captionTop") : t("storage.captionOverview"),
      mono: false,
      rows: [
        [t("storage.aisles"), number(layout.aisles.length)],
        [t("storage.highlightOccupied"), totals.occupied == null ? "—" : number(totals.occupied)],
        [t("storage.highlightEmpty"), totals.free == null ? "—" : number(totals.free)],
      ],
    };
  })();

  return (
    <>
      <div
        ref={mapAreaRef}
        className={`relative select-none overflow-hidden border border-cabina-b1 bg-cabina-s2 ${
          windowFull ? "fixed inset-0 z-[200] rounded-none" : nativeFull ? "rounded-none" : "h-[calc(100dvh-8.25rem)] min-h-[640px] rounded-xl"
        }`}
      >
        <div ref={hostRef} className="absolute inset-0" />
        <HoverTip sink={tipSink} info={slotInfoRef} />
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
            <div className={`pointer-events-auto ${CARD}`}>
              <div className="flex flex-wrap items-center gap-2 px-3 py-2">
                <div className="min-w-0 pr-2">
                  <p className="text-[13px] font-semibold text-cabina-t1">{warehouseLabel}</p>
                  <p className="text-[12px] text-cabina-t2">{layout.aisles.length} {t("storage.aisles")}</p>
                </div>
                <div className="max-w-full overflow-x-auto">
                  <SegmentedControl
                    label={t("storage.journeyLabel")}
                    value={stop === null ? "" : String(stop)}
                    options={STOP_LABELS.map((label, index) => ({ id: String(index), label: t(label) }))}
                    onChange={(id) => goToStop(Number(id))}
                  />
                </div>
                <div className="ml-auto flex flex-wrap items-center gap-2">
                  <form
                    className={`flex h-8 w-48 items-center gap-2 px-3 ${CARD}`}
                    onSubmit={(event) => {
                      event.preventDefault();
                      selectCode(query);
                    }}
                  >
                    <Search className="h-4 w-4 shrink-0 text-cabina-t2" aria-hidden />
                    <input
                      value={query}
                      onChange={(event) => setQuery(event.target.value.toUpperCase())}
                      placeholder={t("storage.searchLocation")}
                      aria-label={t("storage.searchLocation")}
                      list="storage-location-codes"
                      spellCheck={false}
                      className={`min-w-0 flex-1 bg-transparent text-[13px] text-cabina-t1 outline-none ${cabinaFocus}`}
                    />
                    <datalist id="storage-location-codes">
                      {filteredCodes.slice(0, 400).map((code) => (
                        <option key={code} value={code} />
                      ))}
                    </datalist>
                  </form>
                  <Button variant="ink" icon={<Play className="h-3.5 w-3.5" aria-hidden />} onClick={startTour}>
                    {t("storage.tour3d")}
                  </Button>
                  <Button
                    variant="primary"
                    disabled={syncing}
                    icon={<RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} aria-hidden />}
                    onClick={onRefresh}
                  >
                    {syncing ? t("storage.syncing") : t("storage.refreshShort")}
                  </Button>
                  <Button variant="secondary" aria-pressed={expanded} icon={expanded ? <Minimize className="h-4 w-4" aria-hidden /> : <Maximize className="h-4 w-4" aria-hidden />} onClick={() => void toggleFullscreen()}>
                    {expanded ? `${t("storage.exitShort")} (Esc)` : t("storage.fullscreen")}
                  </Button>
                  <Button variant="secondary" className="md:hidden" aria-expanded={filtersOpen} onClick={() => setFiltersOpen((current) => !current)}>
                    {t("storage.filtersToggle")}
                  </Button>
                </div>
              </div>
              <div className={`${filtersOpen ? "flex" : "hidden"} flex-wrap items-center gap-2 border-t border-cabina-b1 px-3 py-2 md:flex`}>
                <FilterSelect label={t("storage.filterAisle")} value={filterAisle} onChange={(value) => changeFilter({ aisle: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {layout.aisles.map((aisle) => (
                    <option key={aisle.id} value={aisle.id}>{aisle.id}</option>
                  ))}
                </FilterSelect>
                <FilterSelect label={t("storage.filterRack")} value={filterRack} onChange={(value) => changeFilter({ rack: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {rackOptions.map((column) => (
                    <option key={column} value={String(column)}>{String(column).padStart(2, "0")}</option>
                  ))}
                </FilterSelect>
                <FilterSelect label={t("storage.filterLevel")} value={filterLevel} onChange={(value) => changeFilter({ level: value })}>
                  <option value="">{t("storage.filterAll")}</option>
                  {levelOptions.map((level) => (
                    <option key={level} value={level}>{level}</option>
                  ))}
                </FilterSelect>
                <FilterSelect label={t("storage.clients")} value={focusClient ?? ""} onChange={(value) => setFocusClient(value || null)}>
                  <option value="">{t("storage.filterAll")}</option>
                  {clientRanking.map((item) => (
                    <option key={item.client} value={item.client}>{item.client}</option>
                  ))}
                </FilterSelect>
                <FilterSelect
                  label={t("storage.viewLabel")}
                  value={view === "overview" || view === "top" ? (stop === null ? view : "") : ""}
                  onChange={(value) => {
                    if (value) showPreset(value as ViewPreset, null);
                  }}
                >
                  <option value="" hidden>{t("storage.viewJourney")}</option>
                  <option value="overview">{t("storage.viewOverview")}</option>
                  <option value="top">{t("storage.viewTop")}</option>
                </FilterSelect>
                <div className="flex flex-wrap gap-1" role="group" aria-label={t("storage.highlightLabel")}>
                  <Chip label={t("storage.highlightNone")} selected={highlight === "none"} onClick={() => setHighlight("none")} />
                  <Chip label={`${t("storage.highlightEmpty")} (${number(counts.empty)})`} selected={highlight === "empty"} onClick={() => setHighlight("empty")} />
                  <Chip label={`${t("storage.highlightOccupied")} (${number(counts.occupied)})`} selected={highlight === "occupied"} onClick={() => setHighlight("occupied")} />
                  <Chip label={`${t("storage.highlightMulti")} (${number(counts.multi)})`} selected={highlight === "multi"} onClick={() => setHighlight("multi")} />
                </div>
                <SegmentedControl
                  label={t("storage.colorLabel")}
                  value={colorMode}
                  options={[
                    { id: "client", label: t("storage.colorClient") },
                    { id: "real", label: t("storage.colorReal") },
                  ]}
                  onChange={(id) => setColorMode(id as ColorMode)}
                />
                {captured ? <p className="ml-auto text-[12px] text-cabina-t2">{t("storage.captured")} {captured}</p> : null}
              </div>
            </div>

            <div className="relative min-h-0 flex-1">
              {panelOpen ? (
                <DetailPanel presentation="dock" open title={detail.title} titleMono={detail.mono} closeLabel={t("storage.close")} onClose={() => setPanelOpen(false)}>
                  {queryError ? <p className="mb-2 text-[12px] text-cabina-neg" role="alert">{queryError}</p> : null}
                  {detail.rows?.map(([label, value]) => (
                    <p key={label} className="flex justify-between gap-3 border-b border-cabina-b1 py-2 text-[13px]">
                      <span className="text-cabina-t2">{label}</span>
                      <span className="text-right font-semibold text-cabina-t1">{value}</span>
                    </p>
                  ))}
                  {selectedCode ? (
                    <>
                      <p className="flex items-center justify-between gap-3 border-b border-cabina-b1 py-2 text-[13px]">
                        <span className="text-cabina-t2">{t("storage.status")}</span>
                        <StatusBadge label={selectedSlot ? t("storage.statusOccupied") : t("storage.statusEmpty")} tone={selectedSlot ? "pos" : "n"} />
                      </p>
                      <p className="flex justify-between gap-3 border-b border-cabina-b1 py-2 text-[13px]">
                        <span className="text-cabina-t2">{t("storage.totalQuantity")}</span>
                        <span className="text-right font-semibold tabular-nums text-cabina-t1">
                          {number(selectedSlot?.lines.reduce((sum, line) => sum + line.quantity, 0) ?? 0)}
                        </span>
                      </p>
                      <ul className="space-y-2 py-2">
                        {selectedSlot?.lines.map((line, index) => (
                          <li key={`${line.sku}-${index}`} className="rounded-lg border border-cabina-b1 p-2.5">
                            <p className="font-mono text-[13px] font-semibold text-cabina-t1">{line.sku}</p>
                            {line.description ? <p className="mt-0.5 text-[12px] text-cabina-t2">{line.description}</p> : null}
                            <p className="mt-1.5 flex items-center justify-between gap-2 text-[12px]">
                              <span className="flex min-w-0 items-center gap-1.5 text-cabina-t1">
                                <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ backgroundColor: clientColors.get(line.client.trim())?.hex ?? FALLBACK_COLOR }} />
                                <span className="truncate">{line.client}</span>
                              </span>
                              <span className="shrink-0 font-semibold tabular-nums text-cabina-t1">{number(line.quantity)} {t("storage.units")}</span>
                            </p>
                          </li>
                        ))}
                      </ul>
                      <p className="mb-1.5 text-center text-[12px] text-cabina-t2">
                        {t("storage.position")} {number(selectedIndex + 1)} {t("storage.of")} {number(filteredCodes.length)}
                      </p>
                      <div className="flex gap-2">
                        <Button variant="secondary" className="flex-1" icon={<ChevronUp className="h-4 w-4" aria-hidden />} onClick={() => stepPosition(-1)}>
                          {t("storage.previousShort")}
                        </Button>
                        <Button variant="secondary" className="flex-1" icon={<ChevronDown className="h-4 w-4" aria-hidden />} onClick={() => stepPosition(1)}>
                          {t("storage.nextShort")}
                        </Button>
                      </div>
                    </>
                  ) : null}
                  {showChips ? (
                    <>
                      <p className="pb-1 pt-2 text-[12px] text-cabina-t2">
                        {number(filteredCodes.length)} {t("storage.filterMatches")}
                        {filteredCodes.length > CHIP_LIMIT ? ` · ${t("storage.filterShowing")} ${CHIP_LIMIT}` : ""}
                      </p>
                      <div className="grid grid-cols-2 gap-1 pb-2">
                        {filteredCodes.slice(0, CHIP_LIMIT).map((code) => {
                          const info = slotInfo.get(code);
                          const mine = focusClient ? info?.clients.includes(focusClient) : false;
                          return (
                            <button key={code} type="button" onClick={() => selectCode(code)} className={`flex items-center gap-1.5 truncate rounded-md border border-cabina-b1 px-2 py-1 text-left font-mono text-[12px] font-semibold text-cabina-t1 ${cabinaFocus}`}>
                              <span className={`h-2 w-2 shrink-0 rounded-full ${mine || info ? "bg-cabina-pos" : "bg-cabina-t3"}`} />
                              {code}
                            </button>
                          );
                        })}
                      </div>
                    </>
                  ) : null}
                </DetailPanel>
              ) : (
                <button type="button" onClick={() => setPanelOpen(true)} className={`pointer-events-auto absolute right-0 top-0 flex h-10 items-center gap-2 px-3 text-[13px] font-semibold text-cabina-t1 ${CARD} ${cabinaFocus}`}>
                  <PanelRightOpen className="h-4 w-4" aria-hidden />
                  {t("storage.detail")}
                </button>
              )}

              <div className="absolute bottom-0 left-0 hidden flex-col items-start gap-2 md:flex">
                {stop !== null && stop >= 2 ? <FloorLegend stop={stop} /> : null}
              </div>

              <button type="button" onClick={() => goToStop(nextStop)} className={`pointer-events-auto absolute bottom-1 left-1/2 flex h-11 -translate-x-1/2 items-center gap-2 rounded-full bg-cabina-y pl-4 pr-2 text-[13px] font-semibold text-cabina-on-y ${cabinaFocus}`}>
                {t(nextLabel)}
                <span className="grid h-8 w-8 place-items-center rounded-full bg-cabina-s1 text-cabina-t1">
                  <ArrowRight className="h-4 w-4" aria-hidden />
                </span>
              </button>

              <div className={`pointer-events-auto absolute bottom-0 right-0 flex items-center gap-2 p-2 ${CARD}`}>
                <div className="relative h-[118px] w-[118px] rounded-full border border-cabina-b1 bg-cabina-s2" role="group" aria-label={selectedCode ? t("storage.moveLocation") : t("storage.moveCamera")}>
                  <Dial className="left-[41px] top-[3px]" label={t("storage.nudgeUp")} onClick={() => move("up")}><ChevronUp className="h-5 w-5" /></Dial>
                  <Dial className="left-[3px] top-[41px]" label={t("storage.nudgeLeft")} onClick={() => move("left")}><ChevronLeft className="h-5 w-5" /></Dial>
                  <Dial className="left-[41px] top-[41px] bg-cabina-y text-cabina-on-y" label={t("storage.overview")} onClick={() => (selectedCode ? clearSelection() : showPreset("overview", null))}><Crosshair className="h-4 w-4" /></Dial>
                  <Dial className="right-[3px] top-[41px]" label={t("storage.nudgeRight")} onClick={() => move("right")}><ChevronRight className="h-5 w-5" /></Dial>
                  <Dial className="bottom-[3px] left-[41px]" label={t("storage.nudgeDown")} onClick={() => move("down")}><ChevronDown className="h-5 w-5" /></Dial>
                </div>
                <div className="flex flex-col overflow-hidden rounded-lg border border-cabina-b1">
                  <button type="button" aria-label={t("storage.nudgeIn")} onClick={() => move("in")} className={`grid h-14 w-10 place-items-center text-cabina-t1 ${cabinaFocus}`}><Plus className="h-4 w-4" /></button>
                  <button type="button" aria-label={t("storage.nudgeOut")} onClick={() => move("out")} className={`grid h-14 w-10 place-items-center border-t border-cabina-b1 text-cabina-t1 ${cabinaFocus}`}><Minus className="h-4 w-4" /></button>
                </div>
              </div>
            </div>
          </div>
        )}
        <p className="pointer-events-none absolute bottom-0.5 left-1/2 z-10 -translate-x-1/2 whitespace-nowrap text-[10px] text-cabina-t3">{NEIGHBORHOOD_ATTRIBUTION}</p>
      </div>
      <StorageInsights
        layout={layout}
        slotInfo={slotInfo}
        clientRanking={clientRanking}
        clientColors={clientColors}
        focusClient={focusClient}
        onFocusClient={setFocusClient}
        aisleId={summaryAisle}
      />
    </>
  );
}

function HoverTip({ sink, info }: { sink: MutableRefObject<TipSink | null>; info: MutableRefObject<Map<string, SlotInfo>> }) {
  const { t, locale } = useTranslation();
  const [tip, setTip] = useState<{ x: number; y: number; code: string; status: string; client: string; quantity: string } | null>(null);
  useEffect(() => {
    sink.current = (slot, x, y) => {
      if (!slot) {
        setTip(null);
        return;
      }
      const row = info.current.get(slot.code);
      const format = locale === "es" ? "es-ES" : "en-US";
      setTip({
        x,
        y,
        code: slot.code,
        status: row ? t("storage.statusOccupied") : t("storage.statusEmpty"),
        client: row?.clients.join(", ") ?? "",
        quantity: row ? row.quantity.toLocaleString(format) : "",
      });
    };
    return () => {
      sink.current = null;
    };
  }, [info, locale, sink, t]);
  if (!tip) return null;
  return (
    <div className="pointer-events-none fixed z-[90] rounded-lg bg-bar-bg px-2.5 py-1.5 text-[12px] text-th-tx shadow-pop" style={{ left: tip.x + 14, top: tip.y + 14 }}>
      <p className="font-mono">{tip.code}</p>
      <p>{tip.status}{tip.client ? ` · ${tip.client}` : ""}{tip.quantity ? ` · ${tip.quantity}` : ""}</p>
    </div>
  );
}

function FilterSelect({ label, value, onChange, children }: { label: string; value: string; onChange: (value: string) => void; children: ReactNode }) {
  return (
    <label className={`flex h-8 items-center gap-1.5 px-2 text-[12px] text-cabina-t2 ${CARD}`}>
      <span className="whitespace-nowrap">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} className={`h-full max-w-[9rem] bg-transparent text-[13px] font-semibold text-cabina-t1 outline-none ${cabinaFocus}`}>
        {children}
      </select>
    </label>
  );
}

function Dial({ className, label, onClick, children }: { className: string; label: string; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-label={label} onClick={onClick} className={`absolute grid h-9 w-9 place-items-center rounded-full text-cabina-t1 ${cabinaFocus} ${className}`}>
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
    <div className={`pointer-events-auto grid gap-1.5 px-3 py-2 text-[12px] font-medium text-cabina-t1 ${CARD}`}>
      <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t2">{t("storage.legendTitle")}</p>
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
  listener: MutableRefObject<((stop: number, progress: number) => void) | null>;
  onExit: () => void;
  onFullscreen: () => void;
  onPause: () => void;
  onSeek: (stop: number) => void;
  onSpeed: () => void;
}) {
  const { t } = useTranslation();
  const bars = useRef<Array<HTMLSpanElement | null>>([]);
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
      <div className={`pointer-events-auto absolute left-0 top-0 flex h-14 items-center gap-3 px-4 ${CARD}`}>
        <span className="text-[18px] font-semibold text-cabina-t1">{t("storage.tourBrand")}</span>
        <span className="h-6 w-px bg-cabina-y" />
        <span className="text-[14px] font-semibold text-cabina-t1">{t("storage.tour3d")}</span>
      </div>
      <div className={`pointer-events-auto absolute right-0 top-0 flex h-14 items-center gap-2 px-2.5 ${CARD}`}>
        <button type="button" onClick={onFullscreen} aria-label={expanded ? t("storage.exitFullscreen") : t("storage.fullscreen")} className={`grid h-8 w-8 place-items-center rounded-lg border border-cabina-b2 text-cabina-t1 ${cabinaFocus}`}>
          {expanded ? <Minimize className="h-4 w-4" /> : <Maximize className="h-4 w-4" />}
        </button>
        <Button variant="primary" icon={<X className="h-4 w-4" aria-hidden />} onClick={onExit}>{t("storage.tourExit")}</Button>
      </div>
      <div className={`pointer-events-auto absolute bottom-3 left-1/2 grid w-[min(70rem,100%)] -translate-x-1/2 grid-cols-1 items-center gap-3 px-4 py-3 md:grid-cols-[1fr_auto] ${CARD}`}>
        <div className="min-w-0" aria-live="polite">
          <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t2">
            {t("storage.tour3d")} · {t("storage.tourStop")} {stop + 1} {t("storage.of")} 4
          </p>
          <h2 className="text-[17px] font-semibold text-cabina-t1">{t(STOP_LABELS[stop] ?? STOP_LABELS[0]!)}</h2>
          <p className="mt-0.5 text-[13px] text-cabina-t2">{t(TOUR_TEXT[stop] ?? TOUR_TEXT[0]!)}</p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" aria-label={t("storage.tourPrev")} disabled={stop === 0} onClick={() => onSeek(stop - 1)} className={`grid h-10 w-10 place-items-center rounded-full border border-cabina-b2 text-cabina-t1 disabled:opacity-40 ${cabinaFocus}`}>
            <SkipBack className="h-4 w-4" />
          </button>
          <button type="button" onClick={onPause} aria-label={paused ? t("storage.tourPlay") : t("storage.tourPause")} className={`grid h-12 w-12 place-items-center rounded-full bg-cabina-y text-cabina-on-y ${cabinaFocus}`}>
            {paused ? <Play className="h-5 w-5" /> : <Pause className="h-5 w-5" />}
          </button>
          <button type="button" aria-label={t("storage.tourNext")} disabled={stop === 3} onClick={() => onSeek(stop + 1)} className={`grid h-10 w-10 place-items-center rounded-full border border-cabina-b2 text-cabina-t1 disabled:opacity-40 ${cabinaFocus}`}>
            <SkipForward className="h-4 w-4" />
          </button>
          <button type="button" onClick={onSpeed} aria-label={t("storage.tourSpeed")} className={`h-10 min-w-12 rounded-lg border border-cabina-b2 px-2 text-[13px] font-semibold text-cabina-t1 ${cabinaFocus}`}>
            {speed}x
          </button>
        </div>
        <ol className="col-span-full grid grid-cols-2 gap-2 md:grid-cols-4">
          {STOP_LABELS.map((label, index) => (
            <li key={label}>
              <button type="button" onClick={() => onSeek(index)} className={`block w-full text-left ${cabinaFocus}`}>
                <span className="mb-1 block h-1.5 overflow-hidden rounded-full bg-cabina-s3">
                  <span ref={(node) => { bars.current[index] = node; }} className="block h-full w-0 bg-cabina-y" />
                </span>
                <span className={`block truncate text-[12px] font-semibold ${index === stop ? "text-cabina-t1" : "text-cabina-t2"}`}>{index + 1}. {t(label)}</span>
              </button>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
