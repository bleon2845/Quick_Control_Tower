import type { BadgeTone } from "@/shared/ui/status-badge";

export function appointmentBlockClass(status: string, arrivedLate: boolean): string {
  const base = (() => {
    switch (status) {
      case "requested":
        return "border border-dashed border-cabina-info bg-cabina-s1 text-cabina-info";
      case "confirmed":
        return "border border-cabina-y/50 bg-cabina-y-soft text-cabina-y-ink";
      case "arrived":
        return "border border-cabina-warn/40 bg-[var(--wash-amber)] text-[var(--ops-ink)]";
      case "at_dock":
        return "border border-cabina-th-bg bg-cabina-th-bg text-cabina-y";
      case "completed":
        return "border border-cabina-b1 bg-cabina-s3 text-cabina-t2";
      case "no_show":
      case "cancelled":
      case "rejected":
        return "border border-cabina-neg/30 bg-[var(--wash-hot)] text-cabina-neg";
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
      return "n";
    case "no_show":
    case "cancelled":
    case "rejected":
      return "neg";
    case "requested":
      return "info";
    default:
      return "n";
  }
}

export function liveStateClass(state: string): string {
  switch (state) {
    case "free":
      return "border border-cabina-pos/30 bg-[var(--wash-pos)] text-cabina-pos";
    case "reserved":
      return "border border-cabina-y/40 bg-cabina-y-soft text-cabina-y-ink";
    case "in_operation":
      return "border border-cabina-th-bg bg-cabina-th-bg text-cabina-y";
    case "over_time":
      return "border-2 border-cabina-neg bg-cabina-th-bg text-cabina-y";
    case "out_of_service":
      return "border border-cabina-b1 bg-cabina-s3 text-cabina-t2 [background-image:repeating-linear-gradient(135deg,transparent,transparent_4px,var(--b1)_4px,var(--b1)_8px)]";
    default:
      return "border border-cabina-b1 bg-cabina-s2 text-cabina-t2";
  }
}
