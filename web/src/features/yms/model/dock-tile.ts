/** Vista pura de la casilla de muelle y KPIs del tablero. */

import type { BoardAppointment, DockBoard, DockBoardDock } from "@/features/yms/model/types";

/** Último segmento tras el último "-"; si no hay guion, el número completo. */
export function shortApptNumber(number: string): string {
  const trimmed = number.trim();
  const idx = trimmed.lastIndexOf("-");
  return idx >= 0 ? trimmed.slice(idx + 1) : trimmed;
}

export type DockTileState =
  | "free"
  | "reserved"
  | "in_operation"
  | "over_time"
  | "out_of_service"
  | "neutral";

export type DockTileFigure = "truck" | "van" | "ghost" | null;

export type DockTileView = {
  state: DockTileState;
  figure: DockTileFigure;
  current: {
    number: string;
    clientShort: string;
    plate: string | null;
    minutes: number | null;
    minutesOver: number | null;
  } | null;
  next: {
    number: string;
    startAt: string;
  } | null;
};

export type BoardKpiView = {
  appointmentsToday: number;
  pendingRequests: number;
  inYard: number;
  atDock: number;
  free: number;
  reserved: number;
  completed: number;
  occupancyPct: number;
};

function findAppt(dock: DockBoardDock, number: string | null): BoardAppointment | null {
  if (!number) return null;
  const inDay = dock.appointments.find((item) => item.number === number);
  if (inDay) return inDay;
  if (dock.current_appointment?.number === number) return dock.current_appointment;
  return null;
}

function figureFor(state: DockTileState, vehicleType: string | null | undefined): DockTileFigure {
  if (state === "reserved") return "ghost";
  if (state === "in_operation" || state === "over_time") {
    return vehicleType === "sprinter_van" ? "van" : "truck";
  }
  return null;
}

function minutesOverFromEnd(endAt: string | null | undefined, nowMs: number): number | null {
  if (!endAt) return null;
  const end = new Date(endAt).getTime();
  if (!Number.isFinite(end) || nowMs <= end) return null;
  return Math.max(0, Math.floor((nowMs - end) / 60_000));
}

export function dockTileView(
  dock: DockBoardDock,
  isToday: boolean,
  nowMs: number = Date.now(),
): DockTileView {
  if (!dock.is_active) {
    return { state: "out_of_service", figure: null, current: null, next: null };
  }
  if (!isToday) {
    return { state: "neutral", figure: null, current: null, next: null };
  }

  const state = dock.live_state as DockTileState;
  const currentAppt =
    findAppt(dock, dock.current_number) ?? dock.current_appointment ?? null;
  const nextAppt = findAppt(dock, dock.next_number);
  const figure = figureFor(state, currentAppt?.vehicle_type);
  const minutesOver =
    state === "over_time" ? minutesOverFromEnd(currentAppt?.end_at, nowMs) : null;

  return {
    state,
    figure,
    current: currentAppt
      ? {
          number: currentAppt.number,
          clientShort: currentAppt.client_shortname,
          plate: currentAppt.plate ?? null,
          minutes: dock.minutes_in_operation,
          minutesOver,
        }
      : null,
    next: nextAppt
      ? {
          number: nextAppt.number,
          startAt: nextAppt.start_at,
        }
      : null,
  };
}

export function boardKpis(board: DockBoard): BoardKpiView {
  const activeDocks = board.docks.filter((dock) => dock.is_active);
  const serviceable = activeDocks.filter((dock) => dock.live_state !== "out_of_service");
  const busy = serviceable.filter(
    (dock) => dock.live_state === "in_operation" || dock.live_state === "over_time",
  );
  const divisor = serviceable.length;
  return {
    appointmentsToday: board.kpis.appointments_today,
    pendingRequests: board.kpis.pending_requests,
    inYard: board.appointments.filter((item) => item.status === "arrived").length,
    atDock: board.kpis.at_dock_now,
    free: activeDocks.filter((dock) => dock.live_state === "free").length,
    reserved: board.docks.filter((dock) => dock.live_state === "reserved").length,
    completed: board.kpis.completed_today,
    occupancyPct: divisor === 0 ? 0 : Math.round((100 * busy.length) / divisor),
  };
}
