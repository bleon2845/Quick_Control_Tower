import rawLayout from "./layout.json";
import type {
  AisleBounds,
  AisleLayout,
  AisleOrientation,
  CatalogAisle,
  FloorZoneLayout,
  RackMetrics,
  SlotSize,
  Vec3,
  WarehouseLayout,
} from "./types";

/**
 * Meters. Location code `{aisle}-{rack}-{level}` (AA-01-A1):
 * the letter is the beam, the digit is the pallet slot on that beam.
 * Orientation "z" runs bays along +Z; "x" runs them along +X.
 * `along` follows the bays. `across` is rack depth, starting at the picking face.
 */
export const RACK_STEEL = {
  upright: 0.08,
  beamHeight: 0.08,
  shelfThickness: 0.045,
} as const;

export const STORAGE_SLOT: SlotSize = {
  width: 1.1,
  depth: 1.25,
  height: 1.45,
};

/** Distance from one picking face to the next. Leaves room for the aisle label. */
const AISLE_ROW_PITCH = 5.8;
const LAYOUT_MARGIN_X = 6;
const LAYOUT_MARGIN_Z = 4;
const LAYOUT_END_PAD = 6;

const LEVEL_PATTERN = /^[A-Z]\d+$/;

export function loadWarehouseLayout(): WarehouseLayout {
  return parseLayout(rawLayout);
}

/**
 * Place catalog aisles as parallel rows along Z, ordered as the API returns them.
 * Mintsoft does not send floor coordinates, so this is a reading layout, not a survey.
 */
export function layoutFromCatalog(aisles: readonly CatalogAisle[]): WarehouseLayout {
  if (aisles.length === 0) {
    throw new Error("Layout: catalog has no aisles");
  }
  const placed: AisleLayout[] = aisles.map((aisle, index) => ({
    id: aisle.id,
    origin: { x: LAYOUT_MARGIN_X + index * AISLE_ROW_PITCH, z: LAYOUT_MARGIN_Z },
    orientation: "z",
    columns: aisle.columns,
    levels: [...aisle.levels],
  }));
  const draft: WarehouseLayout = {
    building: { width: 1, depth: 1 },
    slot: STORAGE_SLOT,
    aisles: placed,
    floorZones: [],
  };
  let maxX = 0;
  let maxZ = 0;
  for (const aisle of placed) {
    const bounds = aisleBounds(aisle, STORAGE_SLOT, 0);
    const label = aisleLabelPoint(aisle, STORAGE_SLOT);
    maxX = Math.max(maxX, bounds.x1, label.x + 1.2);
    maxZ = Math.max(maxZ, bounds.z1);
  }
  return {
    ...draft,
    building: {
      width: maxX + LAYOUT_END_PAD,
      depth: maxZ + LAYOUT_END_PAD,
    },
  };
}

export function warehouseFocus(layout: WarehouseLayout): { target: Vec3; camera: Vec3 } {
  const target = {
    x: layout.building.width / 2,
    y: 6,
    z: layout.building.depth / 2,
  };
  const span = Math.max(layout.building.width, layout.building.depth, 40);
  return {
    target,
    camera: {
      x: target.x - span * 0.42,
      y: span * 0.38,
      z: target.z + span * 0.62,
    },
  };
}

export function rackMetrics(aisle: AisleLayout, slot: SlotSize): RackMetrics {
  const beams = beamOrder(aisle.levels);
  const slotsPerBay = Math.max(...aisle.levels.map((level) => parseLevel(level).slot));
  const bayInner = slotsPerBay * slot.width;
  const pitch = RACK_STEEL.upright + bayInner;
  return {
    upright: RACK_STEEL.upright,
    slotsPerBay,
    bayInner,
    pitch,
    beams,
    beamCount: beams.length,
    rackHeight: beams.length * slot.height,
    length: aisle.columns * pitch,
    depth: slot.depth,
    yaw: aisle.orientation === "x" ? Math.PI / 2 : 0,
  };
}

export function parseLevel(level: string): { beam: string; slot: number } {
  const match = LEVEL_PATTERN.exec(level);
  if (!match) {
    throw new Error(`Layout: invalid level "${level}"`);
  }
  const slot = Number(level.slice(1));
  if (!Number.isInteger(slot) || slot < 1) {
    throw new Error(`Layout: invalid level "${level}"`);
  }
  return { beam: level.charAt(0), slot };
}

export function levelParts(
  level: string,
  levels: readonly string[],
): { beamIndex: number; slotIndex: number } {
  const parsed = parseLevel(level);
  const beamIndex = beamOrder(levels).indexOf(parsed.beam);
  if (beamIndex < 0) {
    throw new Error(`Layout: level ${level} is not on this aisle`);
  }
  return { beamIndex, slotIndex: parsed.slot - 1 };
}

export function worldPoint(aisle: AisleLayout, along: number, across: number, y: number): Vec3 {
  if (aisle.orientation === "z") {
    return { x: aisle.origin.x + across, y, z: aisle.origin.z + along };
  }
  return { x: aisle.origin.x + along, y, z: aisle.origin.z + across };
}

export function aisleBounds(aisle: AisleLayout, slot: SlotSize, pad: number): AisleBounds {
  const metrics = rackMetrics(aisle, slot);
  if (aisle.orientation === "z") {
    return {
      x0: aisle.origin.x - pad,
      x1: aisle.origin.x + metrics.depth + pad,
      z0: aisle.origin.z - pad,
      z1: aisle.origin.z + metrics.length + pad,
    };
  }
  return {
    x0: aisle.origin.x - pad,
    x1: aisle.origin.x + metrics.length + pad,
    z0: aisle.origin.z - pad,
    z1: aisle.origin.z + metrics.depth + pad,
  };
}

export function deckTopY(beamIndex: number, slotHeight: number): number {
  return beamIndex * slotHeight + RACK_STEEL.beamHeight + RACK_STEEL.shelfThickness;
}

export function slotPosition(
  aisle: AisleLayout,
  slot: SlotSize,
  column: number,
  level: string,
): Vec3 {
  const metrics = rackMetrics(aisle, slot);
  const parts = levelParts(level, aisle.levels);
  const along =
    (column - 1) * metrics.pitch +
    metrics.upright / 2 +
    parts.slotIndex * slot.width +
    slot.width / 2;
  const boxHeight = slot.height * 0.52;
  return worldPoint(
    aisle,
    along,
    metrics.depth / 2,
    deckTopY(parts.beamIndex, slot.height) + boxHeight / 2 + 0.01,
  );
}

/** Camera framed on one aisle from the picking side. Occupancy will be read from this view. */
export function aisleEntry(aisle: AisleLayout, slot: SlotSize): { target: Vec3; camera: Vec3 } {
  const metrics = rackMetrics(aisle, slot);
  const bounds = aisleBounds(aisle, slot, 0);
  const target = {
    x: (bounds.x0 + bounds.x1) / 2,
    y: Math.min(metrics.rackHeight * 0.42, 4.5),
    z: (bounds.z0 + bounds.z1) / 2,
  };
  const distance = Math.max(16, metrics.length * 0.42);
  const camera =
    aisle.orientation === "z"
      ? { x: target.x - distance * 0.7, y: target.y + distance * 0.34, z: target.z + distance * 0.72 }
      : { x: target.x + distance * 0.72, y: target.y + distance * 0.34, z: target.z - distance * 0.7 };
  return { target, camera };
}

export function aisleFocus(aisle: AisleLayout, slot: SlotSize): { target: Vec3; camera: Vec3 } {
  const metrics = rackMetrics(aisle, slot);
  const bounds = aisleBounds(aisle, slot, 0);
  const target = {
    x: (bounds.x0 + bounds.x1) / 2,
    y: metrics.rackHeight * 0.38,
    z: (bounds.z0 + bounds.z1) / 2,
  };
  const camera =
    aisle.orientation === "z"
      ? { x: target.x - 16, y: target.y + 11, z: target.z + 18 }
      : { x: target.x + 18, y: target.y + 11, z: target.z - 16 };
  return { target, camera };
}

export function aisleLabelPoint(aisle: AisleLayout, slot: SlotSize): Vec3 {
  const metrics = rackMetrics(aisle, slot);
  if (aisle.orientation === "z") {
    return {
      x: aisle.origin.x - 2.85,
      y: 0.045,
      z: aisle.origin.z + metrics.length / 2,
    };
  }
  return {
    x: aisle.origin.x + metrics.length / 2,
    y: 0.045,
    z: aisle.origin.z - 2.85,
  };
}

function beamOrder(levels: readonly string[]): string[] {
  const beams: string[] = [];
  for (const level of levels) {
    const beam = parseLevel(level).beam;
    if (!beams.includes(beam)) beams.push(beam);
  }
  return beams;
}

function parseLayout(value: unknown): WarehouseLayout {
  const root = expectRecord(value, "layout");
  const building = expectRecord(root.building, "building");
  const slot = expectRecord(root.slot, "slot");
  const aislesRaw = expectArray(root.aisles, "aisles");
  const zonesRaw = expectArray(root.floorZones, "floorZones");
  const aisles = aislesRaw.map((aisle, index) => parseAisle(aisle, index));
  const ids = new Set<string>();
  for (const aisle of aisles) {
    if (ids.has(aisle.id)) throw new Error(`Layout: duplicate aisle "${aisle.id}"`);
    ids.add(aisle.id);
  }
  return {
    building: {
      width: readPositive(building.width, "building.width"),
      depth: readPositive(building.depth, "building.depth"),
    },
    slot: {
      width: readPositive(slot.width, "slot.width"),
      depth: readPositive(slot.depth, "slot.depth"),
      height: readPositive(slot.height, "slot.height"),
    },
    aisles,
    floorZones: zonesRaw.map((zone, index) => parseFloorZone(zone, index)),
  };
}

function parseAisle(value: unknown, index: number): AisleLayout {
  const row = expectRecord(value, `aisles[${index}]`);
  const origin = expectRecord(row.origin, `aisles[${index}].origin`);
  const levels = expectArray(row.levels, `aisles[${index}].levels`).map((level, levelIndex) =>
    expectLevel(level, `aisles[${index}].levels[${levelIndex}]`),
  );
  if (levels.length === 0) throw new Error(`Layout: aisles[${index}].levels is empty`);
  if (new Set(levels).size !== levels.length) {
    throw new Error(`Layout: aisles[${index}] has duplicate levels`);
  }
  return {
    id: expectString(row.id, `aisles[${index}].id`),
    origin: {
      x: readNumber(origin.x, `aisles[${index}].origin.x`),
      z: readNumber(origin.z, `aisles[${index}].origin.z`),
    },
    orientation: expectOrientation(row.orientation, `aisles[${index}].orientation`),
    columns: readPositiveInt(row.columns, `aisles[${index}].columns`),
    levels,
  };
}

function parseFloorZone(value: unknown, index: number): FloorZoneLayout {
  const row = expectRecord(value, `floorZones[${index}]`);
  const position = expectRecord(row.position, `floorZones[${index}].position`);
  return {
    name: expectString(row.name, `floorZones[${index}].name`),
    position: {
      x: readNumber(position.x, `floorZones[${index}].position.x`),
      z: readNumber(position.z, `floorZones[${index}].position.z`),
    },
    rows: readPositiveInt(row.rows, `floorZones[${index}].rows`),
    columns: readPositiveInt(row.columns, `floorZones[${index}].columns`),
    stackHeight: readPositive(row.stackHeight, `floorZones[${index}].stackHeight`),
  };
}

function expectOrientation(value: unknown, label: string): AisleOrientation {
  if (value === "x" || value === "z") return value;
  throw new Error(`Layout: ${label} must be "x" or "z"`);
}

function expectLevel(value: unknown, label: string): string {
  const level = expectString(value, label);
  parseLevel(level);
  return level;
}

function expectString(value: unknown, label: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`Layout: ${label} must be a non-empty string`);
  }
  return value.trim();
}

function expectRecord(value: unknown, label: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Layout: ${label} must be an object`);
  }
  return value as Record<string, unknown>;
}

function expectArray(value: unknown, label: string): unknown[] {
  if (!Array.isArray(value)) throw new Error(`Layout: ${label} must be an array`);
  return value;
}

function readNumber(value: unknown, label: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`Layout: ${label} must be a finite number`);
  }
  return value;
}

function readPositive(value: unknown, label: string): number {
  const number = readNumber(value, label);
  if (number <= 0) throw new Error(`Layout: ${label} must be greater than 0`);
  return number;
}

function readPositiveInt(value: unknown, label: string): number {
  const number = readPositive(value, label);
  if (!Number.isInteger(number)) throw new Error(`Layout: ${label} must be an integer`);
  return number;
}
