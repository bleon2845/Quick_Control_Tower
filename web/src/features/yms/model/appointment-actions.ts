export const OFFICE_ACTIONS = [
  "confirm",
  "modify",
  "reschedule",
  "reject",
  "cancel",
] as const;

export const YARD_ACTIONS = [
  "check_in",
  "dock_in",
  "complete",
  "mark_no_show",
] as const;

export type OfficeAction = (typeof OFFICE_ACTIONS)[number];
export type YardAction = (typeof YARD_ACTIONS)[number];
export type AppointmentBarAction =
  | OfficeAction
  | YardAction
  | "revert";

export type ActionErrorKind = "version" | "dock_busy" | "transition" | "other";

const OFFICE_ACTION_SET = new Set<string>(OFFICE_ACTIONS);

const OFFICE_SECONDARY = ["modify", "reschedule", "reject", "cancel"] as const;

/** Returns only office actions, de-duplicated in the canonical display order. */
export function visibleOfficeActions(allowedActions: string[]): OfficeAction[] {
  const allowed = new Set(allowedActions.filter((action) => OFFICE_ACTION_SET.has(action)));
  return OFFICE_ACTIONS.filter((action) => allowed.has(action));
}

/**
 * Acción primaria de avance según estado, solo si está en allowed.
 * confirmed→check_in, arrived→dock_in, at_dock→complete, requested→confirm.
 */
export function primaryAction(status: string, allowed: string[]): string | null {
  const byStatus: Record<string, string> = {
    confirmed: "check_in",
    arrived: "dock_in",
    at_dock: "complete",
    requested: "confirm",
  };
  const action = byStatus[status] ?? null;
  if (!action) return null;
  return allowed.includes(action) ? action : null;
}

/**
 * Acciones visibles ordenadas: primaria, office modify/reschedule/reject/cancel,
 * mark_no_show, revert al final.
 */
export function visibleActions(allowed: string[], status: string): AppointmentBarAction[] {
  const allowedSet = new Set(allowed);
  const ordered: AppointmentBarAction[] = [];
  const primary = primaryAction(status, allowed);
  if (primary) ordered.push(primary as AppointmentBarAction);

  for (const action of OFFICE_SECONDARY) {
    if (allowedSet.has(action)) ordered.push(action);
  }
  if (allowedSet.has("mark_no_show")) ordered.push("mark_no_show");
  if (allowedSet.has("revert")) ordered.push("revert");
  return ordered;
}

export function reasonNeedsComment(code: string | null | undefined): boolean {
  return code === "other";
}

/** Clasifica un error HTTP de acción de oficina para el mensaje de UI. */
export function actionErrorKind(
  status: number,
  code: string | null | undefined,
): ActionErrorKind {
  if (status !== 409) return "other";
  if (code === "version_conflict") return "version";
  if (code === "dock_busy") return "dock_busy";
  if (code === "invalid_transition") return "transition";
  return "other";
}
