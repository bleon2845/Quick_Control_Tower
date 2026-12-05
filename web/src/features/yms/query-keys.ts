export const ymsKeys = {
  all: ["yms"] as const,
  sites: () => [...ymsKeys.all, "sites"] as const,
  clients: () => [...ymsKeys.all, "clients"] as const,
  docks: (siteId: number) => [...ymsKeys.all, "docks", siteId] as const,
  board: (siteId: number, day: string) => [...ymsKeys.all, "board", siteId, day] as const,
  slots: (siteId: number, day: string, duration: number) =>
    [...ymsKeys.all, "slots", siteId, day, duration] as const,
  ends: (siteId: number, day: string, startAt: string) =>
    [...ymsKeys.all, "ends", siteId, day, startAt] as const,
  me: () => [...ymsKeys.all, "me"] as const,
  appointment: (number: string) => [...ymsKeys.all, "appointment", number] as const,
  settings: (siteId: number) => [...ymsKeys.all, "settings", siteId] as const,
  usHolidays: (siteId: number, year: number) =>
    [...ymsKeys.all, "us-holidays", siteId, year] as const,
};
