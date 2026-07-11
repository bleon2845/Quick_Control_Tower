export const OPERATIONAL_ARRIVAL_STATUS_COLORS: Record<string, string> = {
  FRAUDRISK: "#f472b6",
  ONBACKORDER: "#fb923c",
  NEW: "#FDD402",
  PRINTED: "#a78bfa",
  AWAITINGPICKING: "#67e8f9",
};

export const PICKING_SERIES_COLORS: Record<string, string> = {
  PICKING_START: "#FDD402",
  PICKING_FINISH: "#38bdf8",
};

export function seriesColor(key: string): string {
  return (
    OPERATIONAL_ARRIVAL_STATUS_COLORS[key] ??
    PICKING_SERIES_COLORS[key] ??
    "#94a3b8"
  );
}

/** @deprecated Use seriesColor */
export function statusColor(status: string): string {
  return seriesColor(status);
}
