import type { BadgeTone } from "@/shared/ui/status-badge";

export function appointmentBlockClass(status: string, arrivedLate: boolean): string {
  const base = (() => {
    switch (status) {
      case "requested":
        return "border border-cabina-b2 bg-cabina-s3 text-cabina-t2";
      case "confirmed":
        return "border border-cabina-y bg-cabina-y-soft text-cabina-y-ink";
      case "arrived":
        return "border border-cabina-warn bg-[var(--wash-amber)] text-[var(--ops-ink)]";
      case "at_dock":
        return "border border-[var(--info-ink)] bg-[var(--wash-info)] text-[var(--info-ink)]";
      case "completed":
        return "border border-cabina-pos bg-[var(--wash-pos)] text-cabina-pos";
      case "cancelled":
        return "yms-appt-cancelled border border-cabina-b2 text-cabina-t2";
      case "no_show":
      case "rejected":
        return "border border-cabina-neg bg-[var(--wash-hot)] text-cabina-neg";
      default:
        return "border border-cabina-b1 bg-cabina-s2 text-cabina-t2";
    }
  })();
  return arrivedLate ? `${base} ring-2 ring-cabina-neg` : base;
}

export function appointmentBadgeTone(status: string): BadgeTone {
  switch (status) {
    case "confirmed":
      return "y";
    case "arrived":
      return "warn";
    case "at_dock":
      return "info";
    case "completed":
      return "pos";
    case "cancelled":
      return "n";
    case "no_show":
    case "rejected":
      return "neg";
    case "requested":
      return "n";
    default:
      return "n";
  }
}

export function liveStateClass(state: string): string {
  switch (state) {
    case "free":
      return "border border-cabina-pos bg-[var(--wash-pos)] text-cabina-pos";
    case "reserved":
      return "border border-cabina-y bg-cabina-y-soft text-cabina-y-ink";
    case "in_operation":
      return "border border-cabina-neg bg-cabina-neg text-on-ink";
    case "over_time":
      return "border border-cabina-neg bg-cabina-neg text-on-ink";
    case "out_of_service":
      return "border border-cabina-b1 bg-cabina-s3 text-cabina-t2 [background-image:repeating-linear-gradient(135deg,transparent,transparent_4px,var(--b1)_4px,var(--b1)_8px)]";
    default:
      return "border border-cabina-b1 bg-cabina-s2 text-cabina-t2";
  }
}

/** Fondo y texto de la casilla de muelle (tablero). */
export function dockTileClass(state: string): string {
  switch (state) {
    case "free":
      return "bg-[var(--wash-pos)] text-cabina-pos";
    case "reserved":
      return "bg-cabina-y-soft text-cabina-y-ink";
    case "in_operation":
      return "bg-cabina-neg text-th-tx [&_svg]:text-th-tx";
    case "over_time":
      return "yms-dock-overtime bg-cabina-neg text-th-tx [&_svg]:text-th-tx";
    case "out_of_service":
      return "bg-cabina-s3 text-cabina-t2 [background-image:repeating-linear-gradient(135deg,transparent,transparent_4px,var(--b1)_4px,var(--b1)_8px)]";
    case "neutral":
      return "bg-cabina-s1 text-cabina-t1";
    default:
      return "bg-cabina-s1 text-cabina-t1";
  }
}
