"use client";

import type { CSSProperties, ReactNode } from "react";
import { ArrowUpFromLine } from "lucide-react";
import { formatSiteTime, fillTemplate, siteCalendarDay, siteClockTime } from "@/features/yms/model/format";
import { appointmentBlockClass, liveStateClass } from "@/features/yms/model/status";
import type { BoardAppointment, DockBoard, DockBoardDock } from "@/features/yms/model/types";
import { cabinaFocus } from "@/shared/ui/kpi-card";

export type TimelineScale = "15" | "30" | "60";

type DockTimelineProps = {
  board: DockBoard;
  locale: string;
  scale: TimelineScale;
  labels: {
    requests: string;
    myAppointments: string;
    siteClosed: string;
    siteClosedReason: string;
    ramp: string;
    live: Record<string, string>;
    status: Record<string, string>;
    direction: Record<string, string>;
    blockAria: string;
    next: string;
    minutes: string;
    receiving: Record<string, string>;
    material: Record<string, string>;
  };
  onOpen: (number: string) => void;
  /**
   * Solo personal con permiso de crear: clic en espacio vacío de un muelle o rampa
   * (alineado a 15 min). No se pasa el muelle.
   */
  onScheduleAt?: (slot: { date: string; start: string }) => void;
};

const CLICK_SNAP_MIN = 15;

const PX_PER_MIN: Record<TimelineScale, number> = {
  "15": 3.2,
  "30": 1.8,
  "60": 1.1,
};

const ROW_H = 56;
const LABEL_W = 108;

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

function AppointmentBlock({
  appt,
  windowStart,
  windowEnd,
  pxPerMin,
  timeZone,
  locale,
  labels,
  minutesInOperation,
  onOpen,
}: {
  appt: BoardAppointment;
  windowStart: string;
  windowEnd: string;
  pxPerMin: number;
  timeZone: string;
  locale: string;
  labels: DockTimelineProps["labels"];
  minutesInOperation?: number | null;
  onOpen: (number: string) => void;
}) {
  const style = clippedBlockStyle(appt.start_at, appt.end_at, windowStart, windowEnd, pxPerMin);
  if (!style) return null;

  const startLabel = formatSiteTime(appt.start_at, timeZone, locale);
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
  const fullLabel = receivingParts.length ? `${baseLabel}, ${receivingParts.join(" · ")}` : baseLabel;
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
      <span className="block truncate font-mono text-[11px] font-semibold leading-tight">{appt.number}</span>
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
  liveChip,
  width,
  children,
  icon,
  onEmptyClick,
}: {
  label: string;
  meta?: string;
  liveChip?: ReactNode;
  width: number;
  children: ReactNode;
  icon?: ReactNode;
  /** Recibe el desplazamiento horizontal (px) del clic sobre espacio vacío. */
  onEmptyClick?: (offsetX: number) => void;
}) {
  return (
    <div className="flex border-b border-cabina-b1 last:border-b-0" style={{ minHeight: ROW_H }}>
      <div
        className="sticky left-0 z-[1] flex shrink-0 flex-col justify-center gap-0.5 border-r border-cabina-b1 bg-cabina-s1 px-2"
        style={{ width: LABEL_W }}
      >
        <span className="flex items-center gap-1 truncate font-mono text-[12px] font-semibold text-cabina-t1">
          {icon}
          <span className="truncate">{label}</span>
        </span>
        {meta ? <span className="truncate text-[10.5px] text-cabina-t2">{meta}</span> : null}
        {liveChip}
      </div>
      <div
        className={`relative ${onEmptyClick ? "cursor-pointer" : ""}`}
        style={{ width, minHeight: ROW_H - 1 }}
        onClick={
          onEmptyClick
            ? (event) => {
                if ((event.target as HTMLElement).closest("button")) return;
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

export function DockTimeline({ board, locale, scale, labels, onOpen, onScheduleAt }: DockTimelineProps) {
  const { window_start_utc: windowStart, window_end_utc: windowEnd, site_timezone: timeZone } = board;
  const pxPerMin = PX_PER_MIN[scale];
  const stepMin = Number(scale) as 15 | 30 | 60;

  if (!windowStart || !windowEnd) {
    const closedMessage = board.closure_reason
      ? fillTemplate(labels.siteClosedReason, { reason: board.closure_reason })
      : fillTemplate(labels.siteClosed, { date: board.date });
    return (
      <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 px-4 py-8 text-center text-[13px] text-cabina-t2 shadow-card">
        {closedMessage}
      </div>
    );
  }

  const totalMin = minutesDelta(windowStart, windowEnd);
  const width = Math.max(480, totalMin * pxPerMin);

  const labelStep = scale === "15" ? 30 : 60;
  const ticks: { label: string; left: number }[] = [];
  for (let m = 0; m <= totalMin; m += labelStep) {
    const instant = new Date(new Date(windowStart).getTime() + m * 60_000).toISOString();
    ticks.push({
      label: formatSiteTime(instant, timeZone, locale),
      left: m * pxPerMin,
    });
  }

  const nowLeft =
    board.is_today
      ? Math.min(
          width,
          Math.max(0, minutesDelta(windowStart, new Date().toISOString()) * pxPerMin),
        )
      : null;

  const clientMode = board.docks.length === 0;
  const dockMinutes = new Map(
    board.docks.map((dock) => [dock.current_number, dock.minutes_in_operation] as const),
  );

  function handleScheduleClick(offsetX: number) {
    if (!onScheduleAt) return;
    const minutes = Math.floor(Math.max(0, offsetX) / pxPerMin / CLICK_SNAP_MIN) * CLICK_SNAP_MIN;
    const instant = new Date(new Date(windowStart!).getTime() + minutes * 60_000).toISOString();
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
            windowStart={windowStart!}
            windowEnd={windowEnd!}
            pxPerMin={pxPerMin}
            timeZone={timeZone}
            locale={locale}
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

  return (
    <div className="overflow-x-auto rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <div style={{ width: LABEL_W + width }}>
        <div className="flex border-b border-cabina-b1 bg-cabina-s2">
          <div className="sticky left-0 z-[1] shrink-0 border-r border-cabina-b1 bg-cabina-s2" style={{ width: LABEL_W }} />
          <div className="relative h-8" style={{ width }}>
            <GridLines totalMin={totalMin} width={width} pxPerMin={pxPerMin} stepMin={stepMin} />
            {ticks.map((tick) => (
              <span
                key={`${tick.label}-${tick.left}`}
                className="absolute top-1.5 -translate-x-1/2 font-mono text-[10px] text-cabina-t3"
                style={{ left: tick.left }}
              >
                {tick.label}
              </span>
            ))}
          </div>
        </div>

        <div className="relative">
          {nowLeft != null ? (
            <div
              className="pointer-events-none absolute bottom-0 top-0 z-[2] w-px bg-cabina-neg"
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
              <Lane label={labels.requests} width={width}>
                {renderLaneAppts(board.request_lane)}
              </Lane>
              {board.docks.map((dock) => (
                <Lane
                  key={dock.id}
                  label={dock.kind === "ramp" ? labels.ramp : dock.code}
                  meta={
                    dock.kind === "ramp"
                      ? dock.code
                      : (labels.direction[dock.direction] ?? dock.direction)
                  }
                  icon={
                    dock.kind === "ramp" ? (
                      <ArrowUpFromLine className="h-3.5 w-3.5 shrink-0 text-cabina-t2" aria-hidden />
                    ) : null
                  }
                  width={width}
                  onEmptyClick={onScheduleAt && dock.is_active ? handleScheduleClick : undefined}
                  liveChip={
                    board.is_today ? (
                      <span className={`inline-flex w-fit rounded px-1.5 py-px text-[10px] font-medium ${liveStateClass(dock.live_state)}`}>
                        {labels.live[dock.live_state] ?? dock.live_state}
                        {dock.live_state === "reserved" && dock.next_number
                          ? ` · ${fillTemplate(labels.next, { number: dock.next_number })}`
                          : ""}
                      </span>
                    ) : null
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
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function DockTimelineSkeleton() {
  return (
    <div className="space-y-2 rounded-xl border border-cabina-b1 bg-cabina-s1 p-3 shadow-card" aria-hidden>
      {Array.from({ length: 6 }).map((_, index) => (
        <div key={index} className="flex h-14 animate-pulse gap-2">
          <div className="w-24 rounded-md bg-cabina-s3" />
          <div className="flex-1 rounded-md bg-cabina-s3" />
        </div>
      ))}
    </div>
  );
}
