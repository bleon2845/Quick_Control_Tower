"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { DockTile } from "@/features/yms/components/DockTile";
import { fillTemplate, siteCalendarDay, siteClockTime } from "@/features/yms/model/format";
import { dockTileView } from "@/features/yms/model/dock-tile";
import { appointmentBlockClass } from "@/features/yms/model/status";
import {
  preserveScrollLeftOnPxChange,
  shouldRunTimelineAutoScroll,
  timelineAutoScrollKey,
  timelineAutoScrollLeft,
} from "@/features/yms/model/timeline-scroll";
import type { BoardAppointment, DockBoard, DockBoardDock } from "@/features/yms/model/types";
import { cabinaFocus } from "@/shared/ui/kpi-card";

export type TimelineScale = "15" | "30" | "60";

type DockTimelineProps = {
  board: DockBoard;
  locale: string;
  scale: TimelineScale;
  labels: {
    myAppointments: string;
    siteClosed: string;
    siteClosedReason: string;
    ramp: string;
    dockWord: string;
    live: Record<string, string>;
    status: Record<string, string>;
    direction: Record<string, string>;
    blockAria: string;
    next: string;
    nextPrefix: string;
    minutes: string;
    overMinutes: string;
    plateLabel: string;
    receiving: Record<string, string>;
    material: Record<string, string>;
    legendTitle?: string;
    dockLegendTitle?: string;
    apptLegendTitle?: string;
    apptLegend?: Record<string, string>;
  };
  onOpen: (number: string) => void;
  /**
   * Solo personal con permiso de crear: clic en espacio vacío de un muelle o rampa
   * (alineado a 15 min). No se pasa el muelle.
   */
  onScheduleAt?: (slot: { date: string; start: string }) => void;
};

const CLICK_SNAP_MIN = 15;

/** Mínimo de px/minuto por escala; se amplía si el ancho disponible lo permite. */
const MIN_PX_PER_MIN: Record<TimelineScale, number> = {
  "15": 3.2,
  "30": 1.8,
  "60": 1.1,
};

const ROW_H = 56;
const DOCK_ROW_H = 68;
const LABEL_W = 176;

function minutesDelta(startIso: string, endIso: string): number {
  return (new Date(endIso).getTime() - new Date(startIso).getTime()) / 60_000;
}

function clippedBlockStyle(
  startIso: string,
  endIso: string,
  windowStart: string,
  windowEnd: string,
  pxPerMin: number,
): CSSProperties | null {
  const winStart = new Date(windowStart).getTime();
  const winEnd = new Date(windowEnd).getTime();
  const start = new Date(startIso).getTime();
  const end = new Date(endIso).getTime();
  const clippedStart = Math.max(start, winStart);
  const clippedEnd = Math.min(end, winEnd);
  if (clippedEnd <= clippedStart) return null;

  const totalWidth = ((winEnd - winStart) / 60_000) * pxPerMin;
  const minWidth = 15 * pxPerMin;
  let left = ((clippedStart - winStart) / 60_000) * pxPerMin;
  let width = Math.max(minWidth, ((clippedEnd - clippedStart) / 60_000) * pxPerMin);
  if (left < 0) {
    width += left;
    left = 0;
  }
  if (left + width > totalWidth) {
    width = Math.max(0, totalWidth - left);
  }
  if (width <= 0) return null;
  return { left, width };
}

function tickTransform(left: number, width: number): string {
  if (left <= 0) return "translateX(0)";
  if (left >= width) return "translateX(-100%)";
  return "translateX(-50%)";
}

function AppointmentBlock({
  appt,
  windowStart,
  windowEnd,
  pxPerMin,
  timeZone,
  labels,
  minutesInOperation,
  onOpen,
}: {
  appt: BoardAppointment;
  windowStart: string;
  windowEnd: string;
  pxPerMin: number;
  timeZone: string;
  labels: DockTimelineProps["labels"];
  minutesInOperation?: number | null;
  onOpen: (number: string) => void;
}) {
  const style = clippedBlockStyle(appt.start_at, appt.end_at, windowStart, windowEnd, pxPerMin);
  if (!style) return null;

  const startLabel = siteClockTime(appt.start_at, timeZone);
  const statusLabel = labels.status[appt.status] ?? appt.status;
  const quantity = appt.material_type === "cartons" ? appt.expected_cartons : appt.expected_pallets;
  const receivingParts = [
    appt.receiving_type ? (labels.receiving[appt.receiving_type] ?? appt.receiving_type) : null,
    appt.material_type && quantity != null
      ? `${quantity} ${labels.material[appt.material_type] ?? appt.material_type}`
      : null,
  ].filter((part): part is string => Boolean(part));
  const baseLabel = fillTemplate(labels.blockAria, {
    number: appt.number,
    client: appt.client_shortname,
    time: startLabel,
    status: statusLabel,
  });
  const directionPrefix = appt.direction === "outbound" ? "OUT" : "IN";
  const directionLabel = labels.direction[appt.direction] ?? appt.direction;
  const describedLabel = `${directionLabel}, ${baseLabel}`;
  const fullLabel = receivingParts.length
    ? `${describedLabel}, ${receivingParts.join(" · ")}`
    : describedLabel;
  const narrow = Number(style.width) < 15 * pxPerMin * 2.2;

  return (
    <button
      type="button"
      title={fullLabel}
      aria-label={fullLabel}
      onClick={() => onOpen(appt.number)}
      className={`absolute top-1.5 bottom-1.5 overflow-hidden rounded-md px-1.5 text-left ${cabinaFocus} ${appointmentBlockClass(appt.status, appt.arrived_late)}`}
      style={style}
    >
      <span className="block truncate font-mono text-[11px] font-semibold leading-tight">
        {directionPrefix} · {appt.number}
      </span>
      {!narrow ? (
        <span className="block truncate text-[10.5px] leading-tight opacity-90">{appt.client_shortname}</span>
      ) : null}
      {!narrow && receivingParts.length ? (
        <span className="block truncate text-[10px] leading-tight opacity-80">{receivingParts.join(" · ")}</span>
      ) : null}
      {!narrow && appt.status === "at_dock" && minutesInOperation != null ? (
        <span className="block text-[10px] tabular-nums">{fillTemplate(labels.minutes, { n: minutesInOperation })}</span>
      ) : null}
      {!narrow && appt.reschedule_count > 0 ? (
        <span className="absolute right-1 top-0.5 text-[10px] font-semibold">↻{appt.reschedule_count}</span>
      ) : null}
    </button>
  );
}

function Lane({
  label,
  meta,
  tile,
  width,
  rowHeight = ROW_H,
  children,
  onEmptyClick,
}: {
  label?: string;
  meta?: string;
  tile?: ReactNode;
  width: number;
  rowHeight?: number;
  children: ReactNode;
  /** Desplazamiento horizontal (px) desde el inicio de la franja (incluye scroll). */
  onEmptyClick?: (offsetX: number) => void;
}) {
  return (
    <div className="flex border-b border-cabina-b1 last:border-b-0" style={{ minHeight: rowHeight }}>
      <div
        className="sticky left-0 z-[2] flex shrink-0 flex-col justify-center border-r border-cabina-b1 bg-cabina-s1 p-1"
        style={{ width: LABEL_W }}
      >
        {tile ?? (
          <div className="flex flex-col justify-center gap-0.5 px-1">
            <span className="truncate font-mono text-[12px] font-semibold text-cabina-t1">{label}</span>
            {meta ? <span className="truncate text-[10.5px] text-cabina-t2">{meta}</span> : null}
          </div>
        )}
      </div>
      <div
        className={`relative ${onEmptyClick ? "cursor-pointer" : ""}`}
        style={{ width, minHeight: rowHeight - 1 }}
        onClick={
          onEmptyClick
            ? (event) => {
                if ((event.target as HTMLElement).closest("button")) return;
                // getBoundingClientRect refleja el scroll: left queda a la izquierda del viewport.
                onEmptyClick(event.clientX - event.currentTarget.getBoundingClientRect().left);
              }
            : undefined
        }
      >
        {children}
      </div>
    </div>
  );
}

function GridLines({
  totalMin,
  width,
  pxPerMin,
  stepMin,
}: {
  totalMin: number;
  width: number;
  pxPerMin: number;
  stepMin: number;
}) {
  const lines: number[] = [];
  for (let m = stepMin; m < totalMin; m += stepMin) lines.push(m);
  return (
    <div className="pointer-events-none absolute inset-0" style={{ width }} aria-hidden>
      {lines.map((m) => (
        <div
          key={m}
          className="absolute bottom-0 top-0 w-px bg-cabina-b1"
          style={{ left: m * pxPerMin }}
        />
      ))}
    </div>
  );
}

export function DockTimeline({ board, scale, labels, onOpen, onScheduleAt }: DockTimelineProps) {
  const { window_start_utc: windowStart, window_end_utc: windowEnd, site_timezone: timeZone } = board;
  const stepMin = Number(scale) as 15 | 30 | 60;
  const scrollRef = useRef<HTMLDivElement>(null);
  const lastAutoScrollKeyRef = useRef<string | null>(null);
  const prevPxPerMinRef = useRef(0);
  const [trackWidth, setTrackWidth] = useState(0);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const isOpen = Boolean(windowStart && windowEnd);
  const totalMin = useMemo(
    () => (isOpen ? Math.max(1, minutesDelta(windowStart!, windowEnd!)) : 1),
    [isOpen, windowStart, windowEnd],
  );
  const pxPerMin = Math.max(
    MIN_PX_PER_MIN[scale],
    trackWidth > 0 ? trackWidth / totalMin : MIN_PX_PER_MIN[scale],
  );
  const width = totalMin * pxPerMin;
  const nowLeft =
    isOpen && board.is_today
      ? Math.min(
          width,
          Math.max(0, minutesDelta(windowStart!, new Date(nowMs).toISOString()) * pxPerMin),
        )
      : null;

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 60_000);
    return () => window.clearInterval(id);
  }, []);

  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el || !isOpen) return;
    const measure = () => setTrackWidth(Math.max(0, el.clientWidth - LABEL_W));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [isOpen, windowStart, windowEnd, scale]);

  // Scroll automático solo al montar o al cambiar sitio / fecha / escala.
  // nowLeft / pxPerMin no van en deps: no deben re-disparar el scroll (refetch, reloj, resize).
  useEffect(() => {
    const el = scrollRef.current;
    if (!el || !isOpen) return;
    const nextKey = timelineAutoScrollKey(board.site_id, board.date, scale);
    if (!shouldRunTimelineAutoScroll(lastAutoScrollKeyRef.current, nextKey, trackWidth)) return;
    lastAutoScrollKeyRef.current = nextKey;
    prevPxPerMinRef.current = pxPerMin;
    el.scrollLeft = timelineAutoScrollLeft({
      isToday: board.is_today,
      nowOffsetPx: nowLeft,
      viewportWidth: el.clientWidth,
      labelWidth: LABEL_W,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- solo clave sitio|fecha|escala (+ trackWidth para medir)
  }, [board.site_id, board.date, board.is_today, scale, isOpen, trackWidth]);

  // Resize: conserva la posición relativa; no re-centra en "ahora".
  useLayoutEffect(() => {
    const el = scrollRef.current;
    const prev = prevPxPerMinRef.current;
    if (!el || prev <= 0 || prev === pxPerMin) {
      if (pxPerMin > 0) prevPxPerMinRef.current = pxPerMin;
      return;
    }
    el.scrollLeft = preserveScrollLeftOnPxChange(el.scrollLeft, prev, pxPerMin);
    prevPxPerMinRef.current = pxPerMin;
  }, [pxPerMin]);

  if (!isOpen || !windowStart || !windowEnd) {
    const closedMessage = board.closure_reason
      ? fillTemplate(labels.siteClosedReason, { reason: board.closure_reason })
      : fillTemplate(labels.siteClosed, { date: board.date });
    return (
      <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 px-4 py-8 text-center text-[13px] text-cabina-t2 shadow-card">
        {closedMessage}
      </div>
    );
  }

  const openStart = windowStart;
  const openEnd = windowEnd;

  const labelStep = scale === "15" ? 30 : 60;
  const ticks: { label: string; left: number }[] = [];
  for (let m = 0; m <= totalMin; m += labelStep) {
    const instant = new Date(new Date(openStart).getTime() + m * 60_000).toISOString();
    ticks.push({
      label: siteClockTime(instant, timeZone),
      left: m * pxPerMin,
    });
  }

  const clientMode = board.docks.length === 0;
  const dockMinutes = new Map(
    board.docks.map((dock) => [dock.current_number, dock.minutes_in_operation] as const),
  );

  function handleScheduleClick(offsetX: number) {
    if (!onScheduleAt) return;
    const minutes = Math.floor(Math.max(0, offsetX) / pxPerMin / CLICK_SNAP_MIN) * CLICK_SNAP_MIN;
    const instant = new Date(new Date(openStart).getTime() + minutes * 60_000).toISOString();
    onScheduleAt({ date: siteCalendarDay(instant, timeZone), start: siteClockTime(instant, timeZone) });
  }

  function renderLaneAppts(appts: BoardAppointment[], dock?: DockBoardDock) {
    return (
      <>
        <GridLines totalMin={totalMin} width={width} pxPerMin={pxPerMin} stepMin={stepMin} />
        {appts.map((appt) => (
          <AppointmentBlock
            key={appt.number}
            appt={appt}
            windowStart={openStart}
            windowEnd={openEnd}
            pxPerMin={pxPerMin}
            timeZone={timeZone}
            labels={labels}
            minutesInOperation={
              appt.status === "at_dock"
                ? (dock?.minutes_in_operation ?? dockMinutes.get(appt.number) ?? null)
                : null
            }
            onOpen={onOpen}
          />
        ))}
      </>
    );
  }

  const dockLegend = board.is_today ? (
    <div className="min-w-0">
      {labels.dockLegendTitle ? (
        <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t3">
          {labels.dockLegendTitle}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-cabina-t2">
        {(
          [
            ["free", "bg-[var(--wash-pos)]"],
            ["reserved", "bg-cabina-y-soft"],
            ["in_operation", "bg-cabina-neg"],
            ["over_time", "bg-cabina-neg shadow-[inset_0_0_0_2px_var(--th-tx)]"],
            [
              "out_of_service",
              "bg-cabina-s3 [background-image:repeating-linear-gradient(135deg,transparent,transparent_4px,var(--b1)_4px,var(--b1)_8px)]",
            ],
          ] as const
        ).map(([key, swatch]) => (
          <span key={key} className="inline-flex items-center gap-1.5">
            <span className={`h-2.5 w-2.5 rounded-sm ${swatch}`} aria-hidden />
            {labels.live[key] ?? key}
          </span>
        ))}
      </div>
    </div>
  ) : null;

  const apptLegend = labels.apptLegend ? (
    <div className="min-w-0 sm:ml-auto sm:text-right">
      {labels.apptLegendTitle ? (
        <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.06em] text-cabina-t3">
          {labels.apptLegendTitle}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-cabina-t2 sm:justify-end">
        {(
          [
            ["requested", "border border-cabina-b2 bg-cabina-s3"],
            ["confirmed", "border border-cabina-y bg-cabina-y-soft"],
            ["arrived", "border border-cabina-warn bg-[var(--wash-amber)]"],
            ["at_dock", "border border-[var(--info-ink)] bg-[var(--wash-info)]"],
            ["completed", "border border-cabina-pos bg-[var(--wash-pos)]"],
            ["cancelled", "border border-cabina-b2 yms-appt-cancelled-swatch"],
          ] as const
        ).map(([key, swatch]) => (
          <span key={key} className="inline-flex items-center gap-1.5">
            <span className={`h-2.5 w-2.5 rounded-sm ${swatch}`} aria-hidden />
            {labels.apptLegend?.[key] ?? key}
          </span>
        ))}
      </div>
    </div>
  ) : null;

  const legend =
    dockLegend || apptLegend ? (
      <div className="mb-2 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
        {dockLegend}
        {apptLegend}
      </div>
    ) : null;

  return (
    <div>
      {legend}
    <div
      ref={scrollRef}
      className="overflow-x-auto rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card"
    >
      <div style={{ width: LABEL_W + width, minWidth: "100%" }}>
        <div className="flex border-b border-cabina-b1 bg-cabina-s2">
          <div
            className="sticky left-0 z-[2] shrink-0 border-r border-cabina-b1 bg-cabina-s2"
            style={{ width: LABEL_W }}
          />
          <div className="relative h-8 overflow-visible" style={{ width }}>
            <GridLines totalMin={totalMin} width={width} pxPerMin={pxPerMin} stepMin={stepMin} />
            {ticks.map((tick) => (
              <span
                key={`${tick.label}-${tick.left}`}
                className="absolute top-1.5 whitespace-nowrap font-mono text-[10px] text-cabina-t3"
                style={{ left: tick.left, transform: tickTransform(tick.left, width) }}
              >
                {tick.label}
              </span>
            ))}
          </div>
        </div>

        <div className="relative">
          {nowLeft != null ? (
            <div
              className="pointer-events-none absolute bottom-0 top-0 z-[1] w-px bg-cabina-neg"
              style={{ left: LABEL_W + nowLeft }}
              aria-hidden
            />
          ) : null}

          {clientMode ? (
            <Lane label={labels.myAppointments} width={width}>
              {renderLaneAppts(board.appointments)}
            </Lane>
          ) : (
            <>
              {board.docks.map((dock) => {
                const tile = dockTileView(dock, board.is_today);
                return (
                  <Lane
                    key={dock.id}
                    width={width}
                    rowHeight={DOCK_ROW_H}
                    onEmptyClick={onScheduleAt && dock.is_active ? handleScheduleClick : undefined}
                    tile={
                      <DockTile
                        code={dock.code}
                        isRamp={dock.kind === "ramp"}
                        directionLabel={labels.direction[dock.direction] ?? dock.direction}
                        outOfServiceNote={dock.out_of_service_note}
                        tile={tile}
                        timeZone={timeZone}
                        labels={{
                          dockWord: labels.dockWord,
                          ramp: labels.ramp,
                          live: labels.live,
                          next: labels.nextPrefix,
                          minutes: labels.minutes,
                          overMinutes: labels.overMinutes,
                          plateLabel: labels.plateLabel,
                        }}
                        onOpen={onOpen}
                      />
                    }
                  >
                    {!dock.is_active ? (
                      <div
                        className="absolute inset-y-1 left-0 right-0 rounded-md border border-cabina-b1 bg-cabina-s3 text-[11px] text-cabina-t2 [background-image:repeating-linear-gradient(135deg,transparent,transparent_4px,var(--b1)_4px,var(--b1)_8px)]"
                        aria-hidden
                      />
                    ) : null}
                    {renderLaneAppts(dock.appointments, dock)}
                  </Lane>
                );
              })}
            </>
          )}
        </div>
      </div>
    </div>
    </div>
  );
}
