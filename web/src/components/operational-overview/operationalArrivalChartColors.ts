import { LEDGER_COLORS } from "@/components/kpi/charts/theme";

const DISTRIBUTION = LEDGER_COLORS.statusDistribution;

export const OPERATIONAL_ARRIVAL_STATUS_COLORS: Record<string, string> = {
  FRAUDRISK: DISTRIBUTION[0],
  ONBACKORDER: DISTRIBUTION[1],
  NEW: DISTRIBUTION[2],
  PRINTED: DISTRIBUTION[3],
  AWAITINGPICKING: DISTRIBUTION[4],
};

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

export function seriesColor(key: string): string {
  return seriesColorForStatus(key);
}
