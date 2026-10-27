"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import BrandLogo from "@/components/BrandLogo";
import StorageSummary from "@/components/warehouse/StorageSummary";
import type { ClientColor } from "@/features/storage-map/clients";
import { enumerateAisle, stepLocation, type StepDirection } from "@/features/storage-map/data";
import type { ViewPreset } from "@/features/storage-map/layout";
import type { ColorMode, HighlightFilter, SlotInfo } from "@/features/storage-map/scene";
import type { AisleLayout, OccupiedSlot, WarehouseLayout, WarehouseOccupancy } from "@/features/storage-map/types";
import { NEIGHBORHOOD_ATTRIBUTION } from "@/features/storage-map/neighborhood";
import type { NudgeDirection, StorageMapController } from "@/features/storage-map/ui";
import { useTranslation } from "@/i18n/LanguageProvider";

type Mode = "overview" | "aisle" | "tour";

type Props = {
  layout: WarehouseLayout;
  occupancy: WarehouseOccupancy | null;
  slotColors: ReadonlyMap<string, string>;
  clientColors: ReadonlyMap<string, ClientColor>;
  /** Clients ordered by locations, largest first. */
  clientRanking: ReadonlyArray<{ client: string; locations: number }>;
  /** Warehouse totals from the catalog, for the occupancy gauge. */
  totals: { locations: number; occupied: number };
  /** Small text under the caption, e.g. warehouse id and snapshot time. */
  footnote?: string;
  demo?: boolean;
};

/** Most code chips drawn at once in the location picker. */
const CHIP_LIMIT = 240;
const FALLBACK_COLOR = "#8d9299";

/*
 * The platform runs a light "ledger" theme that remaps text-white, text-quick-yellow,
 * bg-quick-black and form fields to light colors. The map is a dark surface, so it is
 * wrapped in `.qct-dark` (see globals.css) and uses literal colors for the brand yellow
 * and black instead of the quick-* utilities.
 */
const selectClass =
  "h-8 rounded-md border border-white/15 bg-[#1A1A1A] px-2 text-[12px] font-medium text-white outline-none focus:border-[#FDD402]";

type Place = { aisle: AisleLayout; column: number; level: string };

export default function StorageMapView({
  layout,
  occupancy,
  slotColors,
  clientColors,
  clientRanking,
  totals,
  footnote,
  demo,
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

  const [mode, setMode] = useState<Mode>("overview");
  const [aisleId, setAisleId] = useState<string>("");
  const [view, setView] = useState<ViewPreset>("overview");
  const [highlight, setHighlight] = useState<HighlightFilter>("none");
  const [colorMode, setColorMode] = useState<ColorMode>("real");
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [queryError, setQueryError] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState(false);
  const [filterAisle, setFilterAisle] = useState("");
  const [filterRack, setFilterRack] = useState("");
  /** Beam letter (A, B, C…), not the pallet position (A1, A2). */
  const [filterLevel, setFilterLevel] = useState("");
  const [focusClient, setFocusClient] = useState<string | null>(null);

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

  const scopeAisle = mode === "aisle" && aisleId ? aislesById.get(aisleId) : undefined;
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
  const live = useRef({ highlight, colorMode, view, mode, aisleId, selectedCode, focusClient, focusHex });
  live.current = { highlight, colorMode, view, mode, aisleId, selectedCode, focusClient, focusHex };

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
        return false;
      }
      setQueryError(null);
      setSelectedCode(code);
      setQuery(code);
      setPanelOpen(true);
      setMode((current) => (current === "tour" ? "overview" : current));
      setAisleId((current) => (current && current !== place.aisle.id ? place.aisle.id : current));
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

  /** A filter change narrows the picker; with a rack chosen it jumps to the first match. */
  const changeFilter = useCallback(
    (next: { aisle?: string; rack?: string; level?: string }) => {
      const aisle = next.aisle ?? filterAisle;
      const rack = next.aisle !== undefined ? (next.rack ?? "") : (next.rack ?? filterRack);
      const level = next.aisle !== undefined ? (next.level ?? "") : (next.level ?? filterLevel);
      setFilterAisle(aisle);
      setFilterRack(rack);
      setFilterLevel(level);
      const codes = codesFor(aisle, rack, level);
      if (selectedCode && codes.includes(selectedCode)) return;
      const first = codes[0];
      if (rack && first) {
        setSelectedCode(first);
        setQuery(first);
        setQueryError(null);
        mapRef.current?.selectLocation(first, true);
        return;
      }
      setSelectedCode(null);
      setQuery("");
      mapRef.current?.selectLocation(null);
    },
    [codesFor, filterAisle, filterLevel, filterRack, selectedCode],
  );

  /* ------------------------------------------------------------- modes */

  const showAisle = useCallback(
    (id: string) => {
      if (!aislesById.has(id)) return;
      setMode("aisle");
      setAisleId(id);
      setFilterAisle(id);
      setFilterRack("");
      setFilterLevel("");
      setSelectedCode(null);
      mapRef.current?.selectLocation(null);
      mapRef.current?.showAisle(id);
    },
    [aislesById],
  );

  const showOverview = useCallback(() => {
    setMode("overview");
    setView("overview");
    setSelectedCode(null);
    mapRef.current?.selectLocation(null);
    mapRef.current?.showOverview();
  }, []);

  const startTour = useCallback((scope: string) => {
    setMode("tour");
    setAisleId(scope);
    setSelectedCode(null);
    mapRef.current?.startTour(scope || null, () => {
      setMode(scope ? "aisle" : "overview");
    });
  }, []);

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
      if (state.mode === "aisle" && state.aisleId) map.showAisle(state.aisleId);
      else if (state.view !== "overview") map.setView(state.view);
      if (state.selectedCode) map.selectLocation(state.selectedCode, state.mode !== "tour");
      if (state.mode === "tour") setMode(state.aisleId ? "aisle" : "overview");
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
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)) return;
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
  }, [clearSelection, move, windowFull]);

  const selectedSlot = selectedCode ? slotsByCode.get(selectedCode) : undefined;
  const selectedPlace = selectedCode ? locations.get(selectedCode) : undefined;
  const selectedIndex = selectedCode ? filteredCodes.indexOf(selectedCode) : -1;
  const showPanel = panelOpen || Boolean(selectedCode);
  /** Aisle whose level occupancy the summary shows. */
  const summaryAisle = (showPanel && filterAisle) || (mode === "aisle" ? aisleId : "");

  const caption = (() => {
    if (mode === "tour") {
      return {
        title: aisleId ? `${t("storage.captionTour")} · ${t("storage.captionAisle")} ${aisleId}` : t("storage.captionTour"),
        sub: t("storage.captionTourSub"),
      };
    }
    if (selectedCode && selectedPlace) {
      return {
        title: selectedCode,
        sub: `${t("storage.captionAisle")} ${selectedPlace.aisle.id} · ${t("storage.filterRack")} ${String(selectedPlace.column).padStart(2, "0")} · ${t("storage.level")} ${selectedPlace.level}`,
      };
    }
    if (focusClient) {
      const locationsOfClient = clientRanking.find((item) => item.client === focusClient)?.locations ?? 0;
      return {
        title: focusClient,
        sub: `${t("storage.clientFocusActive")} · ${locationsOfClient.toLocaleString()} ${t("storage.locations")}`,
      };
    }
    if (mode === "aisle" && aisleId) {
      const pct = counts.total ? Math.round((counts.occupied / counts.total) * 100) : 0;
      return {
        title: `${t("storage.captionAisle")} ${aisleId}`,
        sub: `${counts.total.toLocaleString()} ${t("storage.locations")} · ${pct}% ${t("storage.occupancy")}`,
      };
    }
    const byView: Record<ViewPreset, [string, string]> = {
      overview: ["storage.captionOverview", "storage.captionOverviewSub"],
      exterior: ["storage.captionExterior", "storage.captionExteriorSub"],
      docks: ["storage.captionDocks", "storage.captionDocksSub"],
      top: ["storage.captionTop", "storage.captionTopSub"],
      neighborhood: ["storage.captionNeighborhood", "storage.captionNeighborhoodSub"],
    };
    const [title, sub] = byView[view];
    return { title: t(title), sub: t(sub) };
  })();

  const modes: Array<{ id: Mode; label: string }> = [
    { id: "overview", label: t("storage.modeOverview") },
    { id: "aisle", label: t("storage.modeAisle") },
    { id: "tour", label: t("storage.modeTour") },
  ];

  return (
    <div className="qct-dark flex min-h-0 min-w-0 flex-1 flex-col gap-2">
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

      <div
        ref={mapAreaRef}
        className={`min-h-0 flex-1 select-none overflow-hidden border border-[#0A0A0A] bg-[#141414] ${
          windowFull ? "fixed inset-0 z-[200] rounded-none" : nativeFull ? "relative rounded-none" : "relative rounded-xl"
        }`}
      >
        <div ref={hostRef} className="absolute inset-0" />

        {/* Top control bar */}
        <div className="pointer-events-auto absolute inset-x-0 top-0 z-20 flex flex-wrap items-center gap-2 border-b border-[#FDD402]/30 bg-[#0A0A0A] px-3 py-2 text-white">
          <BrandLogo className="mr-1 h-5 w-auto" />
          <span className="mr-1 hidden h-6 w-px bg-[#FDD402]/60 lg:block" />
          <div className="flex items-center rounded-md border border-white/15 bg-[#1A1A1A] p-0.5" role="group" aria-label={t("storage.modeLabel")}>
            {modes.map((item) => (
              <button
                key={item.id}
                type="button"
                aria-pressed={mode === item.id}
                onClick={() => {
                  if (item.id === "overview") showOverview();
                  else if (item.id === "aisle") showAisle(aisleId || layout.aisles[0]?.id || "");
                  else startTour(mode === "aisle" ? aisleId : "");
                }}
                className={`h-7 rounded px-2.5 text-[12px] font-semibold transition-colors ${
                  mode === item.id ? "bg-[#FDD402] text-[#0A0A0A]" : "text-[#e5e5e5] hover:bg-[#2A2A2A]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {mode !== "overview" ? (
            <select
              aria-label={t("storage.aislePicker")}
              value={aisleId}
              onChange={(event) => (mode === "tour" ? startTour(event.target.value) : showAisle(event.target.value))}
              className={selectClass}
            >
              {mode === "tour" ? <option value="">{t("storage.tourScopeAll")}</option> : null}
              {layout.aisles.map((aisle) => (
                <option key={aisle.id} value={aisle.id}>
                  {t("storage.captionAisle")} {aisle.id}
                </option>
              ))}
            </select>
          ) : null}

          <label className="flex items-center gap-1.5 text-[11px] uppercase tracking-wide text-[#a3a3a3]">
            {t("storage.highlightLabel")}
            <select
              value={highlight}
              onChange={(event) => setHighlight(event.target.value as HighlightFilter)}
              className={selectClass}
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
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-[11px] uppercase tracking-wide text-[#a3a3a3]">
            {t("storage.viewsLabel")}
            <select
              value={view}
              onChange={(event) => {
                const preset = event.target.value as ViewPreset;
                setView(preset);
                setSelectedCode(null);
                mapRef.current?.selectLocation(null);
                if (mode === "tour") setMode(aisleId ? "aisle" : "overview");
                mapRef.current?.setView(preset);
              }}
              className={selectClass}
            >
              <option value="overview">{t("storage.viewOverview")}</option>
              <option value="exterior">{t("storage.viewExterior")}</option>
              <option value="docks">{t("storage.viewDocks")}</option>
              <option value="top">{t("storage.viewTop")}</option>
              <option value="neighborhood">{t("storage.viewNeighborhood")}</option>
            </select>
          </label>

          <div className="flex items-center rounded-md border border-white/15 bg-[#1A1A1A] p-0.5" role="group" aria-label={t("storage.colorLabel")}>
            {(["client", "real"] as const).map((item) => (
              <button
                key={item}
                type="button"
                aria-pressed={colorMode === item}
                onClick={() => setColorMode(item)}
                className={`h-7 rounded px-2 text-[12px] font-semibold ${
                  colorMode === item ? "bg-[#FDD402] text-[#0A0A0A]" : "text-[#e5e5e5] hover:bg-[#2A2A2A]"
                }`}
              >
                {item === "client" ? t("storage.colorClient") : t("storage.colorReal")}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => (showPanel ? (clearSelection(), setPanelOpen(false)) : setPanelOpen(true))}
            aria-pressed={showPanel}
            className={`h-8 rounded-md border px-3 text-[12px] font-semibold ${
              showPanel
                ? "border-[#FDD402] bg-[#FDD402] text-[#0A0A0A]"
                : "border-[#FDD402]/60 text-[#FDD402] hover:bg-[#FDD402]/10"
            }`}
          >
            {t("storage.locationsButton")}
          </button>

          <span className="ml-auto flex items-center gap-1.5 text-[12px] font-medium text-[#4ade80]">
            <span className="inline-block h-2 w-2 rounded-full bg-[#4ade80]" />
            {demo ? t("storage.demoData") : t("storage.operational")}
          </span>

          <button
            type="button"
            onClick={() => void toggleFullscreen()}
            aria-pressed={expanded}
            aria-label={expanded ? t("storage.exitFullscreen") : t("storage.fullscreen")}
            title={expanded ? `${t("storage.exitFullscreen")} (Esc)` : t("storage.fullscreen")}
            className={`flex h-8 items-center gap-1.5 rounded-md border px-2 text-[12px] font-semibold transition-colors ${
              expanded
                ? "border-[#FDD402] bg-[#FDD402] text-[#0A0A0A] hover:bg-[#FEE566]"
                : "border-white/20 text-[#ffffff] hover:border-[#FDD402] hover:text-[#FDD402]"
            }`}
          >
            <FullscreenIcon expanded={expanded} />
            {expanded ? <span>{t("storage.exitShort")} (Esc)</span> : null}
          </button>
        </div>

        {/* Caption, as in a broadcast lower third */}
        <div className="pointer-events-none absolute bottom-4 left-4 z-10 max-w-[55%] text-[#ffffff] [text-shadow:0_1px_6px_rgba(0,0,0,0.85)]">
          <p className="text-[26px] font-medium leading-tight">{caption.title}</p>
          <p className="mt-1 text-[13px] text-[#f0f0f0]">{caption.sub}</p>
          {footnote ? <p className="mt-1 text-[11px] text-[#c8c8c8]">{footnote}</p> : null}
        </div>

        {/* Direction pad */}
        <div
          className={`pointer-events-auto absolute bottom-4 z-10 transition-[right] ${
            showPanel ? "right-[22.5rem]" : "right-4"
          }`}
        >
          <div className="rounded-lg border border-[#FDD402]/40 bg-[#0A0A0A]/90 p-2">
            <p className="mb-1.5 text-center text-[10px] font-semibold uppercase tracking-wider text-[#FDD402]">
              {selectedCode ? t("storage.moveLocation") : t("storage.moveCamera")}
            </p>
            <div className="grid grid-cols-3 gap-1">
              <span />
              <PadButton label={t("storage.nudgeUp")} onClick={() => move("up")} glyph="▲" />
              <span />
              <PadButton label={t("storage.nudgeLeft")} onClick={() => move("left")} glyph="◀" />
              <PadButton
                label={t("storage.overview")}
                onClick={() => (selectedCode ? clearSelection() : showOverview())}
                glyph="●"
                muted
              />
              <PadButton label={t("storage.nudgeRight")} onClick={() => move("right")} glyph="▶" />
              <span />
              <PadButton label={t("storage.nudgeDown")} onClick={() => move("down")} glyph="▼" />
              <span />
            </div>
            <div className="mt-1 grid grid-cols-2 gap-1">
              <PadButton label={t("storage.nudgeIn")} onClick={() => move("in")} glyph="+" />
              <PadButton label={t("storage.nudgeOut")} onClick={() => move("out")} glyph="−" />
            </div>
          </div>
        </div>
        {/* Required by the OpenStreetMap license (ODbL) for the neighborhood data. */}
        <p className="pointer-events-none absolute bottom-1 left-1/2 z-10 -translate-x-1/2 text-[10px] text-[#c8c8c8] [text-shadow:0_1px_3px_rgba(0,0,0,0.9)]">
          {NEIGHBORHOOD_ATTRIBUTION}
        </p>
        <p className="pointer-events-none absolute bottom-1 right-4 z-10 hidden text-[10px] text-[#9a9a9a] xl:block">
          {t("storage.keyboardHint")}
        </p>

        {/* Location panel: filters first, then the position picker they narrow down */}
        {showPanel ? (
          <aside className="pointer-events-auto absolute bottom-3 right-3 top-[3.75rem] z-20 flex w-[21rem] flex-col overflow-hidden rounded-xl border border-[#FDD402]/40 bg-[#0A0A0A]/95 text-[#ffffff]">
            <div className="shrink-0 border-b border-white/10 p-3">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#FDD402]">
                  {t("storage.locationsButton")}
                </p>
                <button
                  type="button"
                  aria-label={t("storage.close")}
                  onClick={() => {
                    clearSelection();
                    setPanelOpen(false);
                  }}
                  className="flex h-7 w-7 items-center justify-center rounded-md border border-white/20 text-[#ffffff] hover:border-[#FDD402] hover:text-[#FDD402]"
                >
                  ✕
                </button>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-1.5">
                <FilterSelect
                  label={t("storage.filterAisle")}
                  value={filterAisle}
                  allLabel={t("storage.filterAll")}
                  options={layout.aisles.map((aisle) => ({ value: aisle.id, label: aisle.id }))}
                  onChange={(value) => changeFilter({ aisle: value })}
                />
                <FilterSelect
                  label={t("storage.filterRack")}
                  value={filterRack}
                  allLabel={t("storage.filterAll")}
                  options={rackOptions.map((column) => ({ value: String(column), label: String(column).padStart(2, "0") }))}
                  onChange={(value) => changeFilter({ rack: value })}
                />
                <FilterSelect
                  label={t("storage.filterLevel")}
                  value={filterLevel}
                  allLabel={t("storage.filterAll")}
                  options={levelOptions.map((level) => ({ value: level, label: level }))}
                  onChange={(value) => changeFilter({ level: value })}
                />
              </div>

              <p className="mt-3 text-[11px] font-semibold uppercase tracking-wider text-[#a3a3a3]">
                {t("storage.selectPosition")}
              </p>
              <form
                className="mt-1 flex gap-1.5"
                onSubmit={(event) => {
                  event.preventDefault();
                  selectCode(query);
                }}
              >
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value.toUpperCase())}
                  placeholder={filteredCodes[0] ?? "AA-01-A1"}
                  list="storage-location-codes"
                  spellCheck={false}
                  className="h-10 min-w-0 flex-1 rounded-md border border-[#FDD402]/70 bg-[#1A1A1A] px-3 font-mono text-[16px] font-semibold tracking-wide text-white outline-none focus:border-[#FDD402]"
                />
                <datalist id="storage-location-codes">
                  {filteredCodes.slice(0, 400).map((code) => (
                    <option key={code} value={code} />
                  ))}
                </datalist>
                <button
                  type="button"
                  aria-label={t("storage.previousPosition")}
                  onClick={() => stepPosition(-1)}
                  className="h-10 w-9 rounded-md border border-white/20 bg-[#1A1A1A] text-[#ffffff] hover:border-[#FDD402] hover:text-[#FDD402]"
                >
                  ▲
                </button>
                <button
                  type="button"
                  aria-label={t("storage.nextPosition")}
                  onClick={() => stepPosition(1)}
                  className="h-10 w-9 rounded-md border border-white/20 bg-[#1A1A1A] text-[#ffffff] hover:border-[#FDD402] hover:text-[#FDD402]"
                >
                  ▼
                </button>
              </form>
              <p className="mt-1 text-[11px] text-[#a3a3a3]">
                {queryError ??
                  (selectedIndex >= 0
                    ? `${t("storage.position")} ${(selectedIndex + 1).toLocaleString()} ${t("storage.of")} ${filteredCodes.length.toLocaleString()}`
                    : `${filteredCodes.length.toLocaleString()} ${t("storage.filterMatches")}`)}
              </p>
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto p-3">
              {selectedCode ? (
                <>
                  <div className="grid grid-cols-3 gap-2">
                    <Stat label={t("storage.status")}>
                      <span className={selectedSlot ? "text-[#4ade80]" : "text-[#38bdf8]"}>
                        {selectedSlot ? t("storage.statusOccupied") : t("storage.statusEmpty")}
                      </span>
                    </Stat>
                    <Stat label={t("storage.contents")}>{(selectedSlot?.lines.length ?? 0).toLocaleString()}</Stat>
                    <Stat label={t("storage.totalQuantity")}>
                      {(selectedSlot?.lines.reduce((sum, line) => sum + line.quantity, 0) ?? 0).toLocaleString()}
                    </Stat>
                  </div>
                  <ul className="mt-3 space-y-2">
                    {selectedSlot?.lines.map((line, index) => (
                      <li
                        key={`${line.sku}-${index}`}
                        className={`rounded-lg border p-2.5 ${
                          index === 0 ? "border-[#FDD402]/70 bg-[#FDD402]/10" : "border-white/10 bg-[#ffffff08]"
                        }`}
                      >
                        <p className="font-mono text-[14px] font-bold text-[#FDD402]">{line.sku}</p>
                        {line.description ? <p className="mt-0.5 text-[12px] text-[#e5e5e5]">{line.description}</p> : null}
                        <div className="mt-2 flex items-end justify-between gap-2 text-[11px]">
                          <span className="flex min-w-0 items-center gap-1.5 text-[#cfcfcf]">
                            <span
                              className="inline-block h-3 w-3 shrink-0 rounded-sm border border-white/30"
                              style={{ backgroundColor: clientColors.get(line.client.trim())?.hex ?? FALLBACK_COLOR }}
                            />
                            <span className="truncate">{line.client}</span>
                          </span>
                          <span className="shrink-0 text-right text-[#a3a3a3]">
                            <span className="block text-[10px] uppercase tracking-wide">{t("storage.units")}</span>
                            <span className="text-[14px] font-semibold text-[#ffffff]">{line.quantity.toLocaleString()}</span>
                          </span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <>
                  {filteredCodes.length > CHIP_LIMIT ? (
                    <p className="mb-2 text-[11px] text-[#a3a3a3]">
                      {t("storage.filterShowing")} {CHIP_LIMIT}
                    </p>
                  ) : null}
                  <div className="grid grid-cols-3 gap-1">
                    {filteredCodes.slice(0, CHIP_LIMIT).map((code) => {
                      const info = slotInfo.get(code);
                      const mine = focusClient ? info?.clients.includes(focusClient) : false;
                      return (
                        <button
                          key={code}
                          type="button"
                          onClick={() => selectCode(code)}
                          className="flex items-center gap-1 truncate rounded border border-white/15 bg-[#1A1A1A] px-1.5 py-1 text-left font-mono text-[11px] text-[#f5f5f5] hover:border-[#FDD402] hover:text-[#FDD402]"
                        >
                          <span
                            className="inline-block h-2 w-2 shrink-0 rounded-full"
                            style={{
                              backgroundColor: mine ? (focusHex ?? "#22c55e") : info ? "#22c55e" : "#38bdf8",
                            }}
                          />
                          {code}
                        </button>
                      );
                    })}
                  </div>
                </>
              )}
            </div>
          </aside>
        ) : null}
      </div>
    </div>
  );
}

/** Four corners pointing out (enter) or in (exit). */
function FullscreenIcon({ expanded }: { expanded: boolean }) {
  const corners = expanded
    ? ["M6 2v4H2", "M10 2v4h4", "M6 14v-4H2", "M10 14v-4h4"]
    : ["M2 6V2h4", "M14 6V2h-4", "M2 10v4h4", "M14 10v4h-4"];
  return (
    <svg viewBox="0 0 16 16" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
      {corners.map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

function PadButton({
  label,
  glyph,
  onClick,
  muted,
}: {
  label: string;
  glyph: string;
  onClick: () => void;
  muted?: boolean;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className={`flex h-8 w-9 items-center justify-center rounded-md border text-[14px] transition-colors ${
        muted
          ? "border-white/15 bg-[#141414] text-[#9a9a9a] hover:border-[#FDD402] hover:text-[#FDD402]"
          : "border-white/25 bg-[#1A1A1A] text-[#ffffff] hover:border-[#FDD402] hover:bg-[#FDD402] hover:text-[#0A0A0A]"
      }`}
    >
      {glyph}
    </button>
  );
}

function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-white/15 bg-[#1A1A1A] px-2.5 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-[#a3a3a3]">{label}</p>
      <p className="mt-1 truncate text-[16px] font-semibold text-[#ffffff]">{children}</p>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  allLabel,
  options,
  onChange,
}: {
  label: string;
  value: string;
  allLabel: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex min-w-0 flex-col gap-0.5">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-[#a3a3a3]">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-8 min-w-0 rounded-md border border-white/15 bg-[#1A1A1A] px-1.5 text-[12px] text-white outline-none focus:border-[#FDD402]"
      >
        <option value="">{allLabel}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

