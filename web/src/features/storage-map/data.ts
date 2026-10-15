import type { AisleLayout, SlotStatus, StorageLocation } from "./types";

export const PREVIEW_AISLE_ID = "AA";

export const LOCATION_COLORS = {
  occupied: "#8d9299",
  blocked: "#d23b3b",
} as const;

export function formatLocationCode(aisleId: string, column: number, level: string): string {
  return `${aisleId}-${String(column).padStart(2, "0")}-${level}`;
}

export function enumerateAisle(aisle: AisleLayout): Array<Pick<StorageLocation, "code" | "column" | "level">> {
  const rows: Array<Pick<StorageLocation, "code" | "column" | "level">> = [];
  for (let column = 1; column <= aisle.columns; column += 1) {
    for (const level of aisle.levels) {
      rows.push({
        code: formatLocationCode(aisle.id, column, level),
        column,
        level,
      });
    }
  }
  return rows;
}

/** Stable sample occupancy until phase 2 loads the locations API. */
export function buildPreviewOccupancy(aisle: AisleLayout): StorageLocation[] {
  return enumerateAisle(aisle).map((row) => {
    const status = sampleStatus(row.code);
    const mix = hashCode(row.code);
    return {
      ...row,
      aisleId: aisle.id,
      status,
      sku: `SKU-${10000 + (mix % 90000)}`,
      description: `Pallet ${row.code}`,
      quantity: status === "empty" ? 0 : (mix % 40) + 1,
    };
  });
}

function sampleStatus(code: string): SlotStatus {
  const bucket = hashCode(code) % 10;
  if (bucket <= 1) return "empty";
  if (bucket === 2) return "blocked";
  return "occupied";
}

function hashCode(code: string): number {
  let hash = 2166136261;
  for (let index = 0; index < code.length; index += 1) {
    hash ^= code.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}
