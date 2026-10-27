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

export type StepDirection = "left" | "right" | "up" | "down";

/**
 * Next location from (column, level) on the same aisle.
 * Left/right walks every pallet position along the beam; up/down changes beam
 * and keeps the pallet position when the level exists.
 */
export function stepLocation(
  aisle: AisleLayout,
  column: number,
  level: string,
  direction: StepDirection,
): { column: number; level: string } | null {
  const beam = level.charAt(0);
  const position = Number(level.slice(1));
  if (direction === "left" || direction === "right") {
    const onBeam = aisle.levels
      .filter((item) => item.charAt(0) === beam)
      .sort((a, b) => Number(a.slice(1)) - Number(b.slice(1)));
    const order: Array<{ column: number; level: string }> = [];
    for (let col = 1; col <= aisle.columns; col += 1) {
      for (const item of onBeam) order.push({ column: col, level: item });
    }
    const index = order.findIndex((item) => item.column === column && item.level === level);
    if (index < 0) return null;
    return order[index + (direction === "right" ? 1 : -1)] ?? null;
  }
  const beams: string[] = [];
  for (const item of aisle.levels) {
    if (!beams.includes(item.charAt(0))) beams.push(item.charAt(0));
  }
  const next = beams[beams.indexOf(beam) + (direction === "up" ? 1 : -1)];
  if (!next) return null;
  const candidates = aisle.levels
    .filter((item) => item.charAt(0) === next)
    .sort((a, b) => Math.abs(Number(a.slice(1)) - position) - Math.abs(Number(b.slice(1)) - position));
  const target = candidates[0];
  return target ? { column, level: target } : null;
}
