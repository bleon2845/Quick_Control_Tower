import { LEDGER_COLORS, seriesColor as ledgerSeriesColor } from "@/components/kpi/charts/theme";

const ARRIVAL_KEYS = ["FRAUDRISK", "ONBACKORDER", "NEW", "PRINTED", "AWAITINGPICKING"] as const;

export const OPERATIONAL_ARRIVAL_STATUS_COLORS: Record<string, string> = Object.fromEntries(
  ARRIVAL_KEYS.map((key, index) => [key, ledgerSeriesColor(index)]),
);

export const PICKING_SERIES_COLORS: Record<string, string> = {
  PICKING_START: LEDGER_COLORS.ink,
  PICKING_FINISH: LEDGER_COLORS.gold,
};

export function seriesColorForStatus(key: string): string {
  return (
    OPERATIONAL_ARRIVAL_STATUS_COLORS[key] ??
    PICKING_SERIES_COLORS[key] ??
    LEDGER_COLORS.ink3
  );
}

/** @deprecated Use seriesColorForStatus */
export function statusColor(status: string): string {
  return seriesColorForStatus(status);
}

export function seriesColor(key: string): string {
  return seriesColorForStatus(key);
}
