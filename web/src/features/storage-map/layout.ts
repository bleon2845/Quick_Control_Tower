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

/** Wood pallet under every location. Cartons stack on top only when occupied. */
export const PALLET_THICKNESS = 0.14;
export const CARGO_HEIGHT = 0.9;
/** Placeholder until each SKU sends its TiHi. Each layer is one tier of cartons. */
export const DEFAULT_TIHI_LAYERS = 3;
export const CARTON_LAYER_HEIGHT = 0.3;

/** Distance from one picking face to the next. Leaves room for the aisle label. */
const AISLE_ROW_PITCH = 5.8;
const LAYOUT_MARGIN_X = 6;
/** Room in front of the racks for the dock doors and the forklift lane. */
const LAYOUT_MARGIN_Z = 16;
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
  // Seen from the docks (looking toward +Z) +X is on the left, so the first aisle
  // gets the largest X and the aisles read left to right from the dock doors.
  const placed: AisleLayout[] = aisles.map((aisle, index) => ({
    id: aisle.id,
    origin: { x: LAYOUT_MARGIN_X + (aisles.length - 1 - index) * AISLE_ROW_PITCH, z: LAYOUT_MARGIN_Z },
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
  return worldPoint(
    aisle,
    along,
    metrics.depth / 2,
    deckTopY(parts.beamIndex, slot.height) + PALLET_THICKNESS + CARGO_HEIGHT / 2,
  );
}

/** The yard sits one dock height below the warehouse floor, like a real dock well. */
export const GROUND_Y = -1.2;
const THREE_DEG = Math.PI / 180;
export const DOOR_WIDTH = 3.2;
export const DOOR_HEIGHT = 3.6;
/** Depth of the inbound/outbound staging apron painted behind the dock wall. */
export const STAGING_DEPTH = 12;

export type CameraPose = { target: Vec3; camera: Vec3 };
export type TourStep = CameraPose & { duration: number };
export type ViewPreset = "exterior" | "overview" | "docks" | "top" | "neighborhood";

export type BuildingShell = {
  width: number;
  depth: number;
  roofY: number;
  /** Dock door centers along X, on the front wall (z = 0). */
  docks: number[];
  /** Dock indexes with a trailer backed in. */
  docked: Set<number>;
  /** Open door the guided tour walks through. */
  tourDock: number;
  /** Free door the animated truck backs into, or -1. */
  arrivalDock: number;
};

export function buildingShell(layout: WarehouseLayout): BuildingShell {
  let rackHeight = 0;
  for (const aisle of layout.aisles) {
    rackHeight = Math.max(rackHeight, rackMetrics(aisle, layout.slot).rackHeight);
  }
  const width = layout.building.width;
  const usable = Math.max(width - 8, DOOR_WIDTH);
  const count = Math.max(2, Math.min(16, Math.floor(usable / 5)));
  const docks: number[] = [];
  for (let index = 0; index < count; index += 1) {
    docks.push(4 + DOOR_WIDTH / 2 + ((usable - DOOR_WIDTH) * index) / Math.max(count - 1, 1));
  }
  const docked = new Set<number>();
  docks.forEach((_, index) => {
    if (index % 3 === 0 || index % 5 === 4) docked.add(index);
  });
  const free = docks.findIndex((_, index) => !docked.has(index));
  const arrival = docks.findIndex((_, index) => !docked.has(index) && index !== free);
  return {
    width,
    depth: layout.building.depth,
    roofY: Math.max(8.5, rackHeight + 2.2),
    docks,
    docked,
    tourDock: free >= 0 ? free : 0,
    arrivalDock: arrival,
  };
}

function viewSpan(layout: WarehouseLayout): number {
  return Math.max(layout.building.width, layout.building.depth, 40);
}

export function warehouseFocus(layout: WarehouseLayout): CameraPose {
  return viewPreset(layout, "overview");
}

export function viewPreset(layout: WarehouseLayout, preset: ViewPreset): CameraPose {
  const width = layout.building.width;
  const depth = layout.building.depth;
  const span = viewSpan(layout);
  switch (preset) {
    case "exterior":
      // Down the real truck court, along the dock face.
      return {
        camera: { x: width + 26, y: 8, z: -20 },
        target: { x: width * 0.35, y: 2.5, z: -2 },
      };
    case "neighborhood":
      return {
        camera: { x: width / 2 - 260, y: 290, z: -360 },
        target: { x: width / 2, y: 0, z: depth * 0.3 },
      };
    case "docks":
      return {
        camera: { x: width * 0.62, y: 5.4, z: STAGING_DEPTH + 2.6 },
        target: { x: width * 0.42, y: 1.2, z: 1 },
      };
    case "top":
      return {
        camera: { x: width / 2, y: span * 1.2, z: depth / 2 - span * 0.03 },
        target: { x: width / 2, y: 0, z: depth / 2 },
      };
    case "overview":
    default:
      return {
        camera: { x: width * 0.5 - span * 0.12, y: span * 0.5, z: -span * 0.32 },
        target: { x: width / 2, y: 0, z: depth * 0.48 },
      };
  }
}

/** Distance along the aisle to the center of a location. */
export function slotAlong(aisle: AisleLayout, slot: SlotSize, column: number, level: string): number {
  const metrics = rackMetrics(aisle, slot);
  const parts = levelParts(level, aisle.levels);
  return (column - 1) * metrics.pitch + metrics.upright / 2 + parts.slotIndex * slot.width + slot.width / 2;
}

/** Facing the picking face square on, far enough to see every beam. */
export function aisleFrontal(aisle: AisleLayout, slot: SlotSize, along?: number, fovDeg = 50): CameraPose {
  const metrics = rackMetrics(aisle, slot);
  const at = along ?? Math.min(metrics.length / 2, 9);
  const half = THREE_DEG * (fovDeg / 2);
  const distance = ((metrics.rackHeight / 2 + 1) / Math.tan(half)) * 1.22;
  const y = metrics.rackHeight * 0.48;
  return {
    camera: worldPoint(aisle, at, -distance, y),
    target: worldPoint(aisle, at, 0, y),
  };
}

/** Eye level in the lane, looking down the aisle. */
export function aisleWalk(aisle: AisleLayout, slot: SlotSize, along: number): CameraPose {
  return {
    camera: worldPoint(aisle, along, -2.2, 1.7),
    target: worldPoint(aisle, along + 6, -0.7, 1.9),
  };
}

/** Close, slightly oblique view of one location, like a picker standing in front of it. */
export function slotView(aisle: AisleLayout, slot: SlotSize, column: number, level: string): CameraPose {
  const metrics = rackMetrics(aisle, slot);
  const parts = levelParts(level, aisle.levels);
  const along = slotAlong(aisle, slot, column, level);
  const y = deckTopY(parts.beamIndex, slot.height) + PALLET_THICKNESS + CARGO_HEIGHT / 2;
  return {
    camera: worldPoint(aisle, along - 1.7, -4.2, Math.min(y + 0.9, metrics.rackHeight + 0.5)),
    target: worldPoint(aisle, along, metrics.depth * 0.3, y),
  };
}

/** Yard → dock door → staging → aisle fronts → down the first aisle → up to the overview. */
export function warehouseTour(layout: WarehouseLayout): TourStep[] {
  const shell = buildingShell(layout);
  const width = layout.building.width;
  const door = shell.docks[shell.tourDock] ?? width / 2;
  const first = layout.aisles[0];
  const last = layout.aisles[layout.aisles.length - 1] ?? first;
  const steps: TourStep[] = [
    { ...viewPreset(layout, "exterior"), duration: 3 },
    {
      camera: { x: door - 6, y: 5, z: -22 },
      target: { x: door, y: 1.5, z: 0 },
      duration: 5,
    },
    {
      camera: { x: door, y: 2.2, z: -4 },
      target: { x: door, y: 1.8, z: 8 },
      duration: 4,
    },
    {
      camera: { x: door, y: 2.0, z: 4 },
      target: { x: door + 4, y: 1.2, z: 14 },
      duration: 3.5,
    },
    { ...viewPreset(layout, "docks"), duration: 4 },
  ];
  if (first && last) {
    const metrics = rackMetrics(first, layout.slot);
    steps.push({
      camera: { x: first.origin.x - 3, y: 3, z: first.origin.z - 4 },
      target: { x: last.origin.x, y: 1.8, z: first.origin.z + 4 },
      duration: 4,
    });
    const walkEnd = Math.max(metrics.length - 6, 2);
    steps.push({ ...aisleWalk(first, layout.slot, 0), duration: 3 });
    steps.push({
      ...aisleWalk(first, layout.slot, walkEnd),
      duration: Math.max(5, Math.min(walkEnd / 1.6, 18)),
    });
  }
  steps.push({ ...viewPreset(layout, "overview"), duration: 5 });
  return steps;
}

/** Dolly along the face of one aisle, then walk it at eye level. */
export function aisleTour(aisle: AisleLayout, slot: SlotSize): TourStep[] {
  const metrics = rackMetrics(aisle, slot);
  const start = Math.min(metrics.length / 2, 7);
  const end = Math.max(metrics.length - start, start);
  const dolly = Math.max(5, Math.min((end - start) / 2.2, 22));
  const walkEnd = Math.max(metrics.length - 6, 2);
  return [
    { ...aisleFrontal(aisle, slot, start), duration: 2.5 },
    { ...aisleFrontal(aisle, slot, end), duration: dolly },
    { ...aisleWalk(aisle, slot, -3), duration: 4 },
    { ...aisleWalk(aisle, slot, walkEnd), duration: Math.max(5, Math.min(walkEnd / 1.6, 20)) },
    { ...aisleFrontal(aisle, slot, start), duration: 4 },
  ];
}

export function aisleFocus(aisle: AisleLayout, slot: SlotSize): CameraPose {
  return aisleFrontal(aisle, slot);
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

export function beamOrder(levels: readonly string[]): string[] {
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
