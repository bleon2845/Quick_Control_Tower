export const ymsKeys = {
  all: ["yms"] as const,
  sites: () => [...ymsKeys.all, "sites"] as const,
  clients: () => [...ymsKeys.all, "clients"] as const,
  docks: (siteId: number) => [...ymsKeys.all, "docks", siteId] as const,
  board: (siteId: number, day: string) => [...ymsKeys.all, "board", siteId, day] as const,
  slots: (siteId: number, day: string, duration: number, direction: string) =>
    [...ymsKeys.all, "slots", siteId, day, duration, direction] as const,
  ends: (siteId: number, day: string, startAt: string, direction: string) =>
    [...ymsKeys.all, "ends", siteId, day, startAt, direction] as const,
  me: () => [...ymsKeys.all, "me"] as const,
  appointment: (number: string) => [...ymsKeys.all, "appointment", number] as const,
  dockOptions: (
    number: string,
    startAt?: string,
    duration?: number,
    purpose: string = "schedule",
  ) =>
    [...ymsKeys.all, "dock-options", number, startAt ?? "", duration ?? 0, purpose] as const,
  reasonCodes: (action: string) => [...ymsKeys.all, "reason-codes", action] as const,
  settings: (siteId: number) => [...ymsKeys.all, "settings", siteId] as const,
  usHolidays: (siteId: number, year: number) =>
    [...ymsKeys.all, "us-holidays", siteId, year] as const,
};
