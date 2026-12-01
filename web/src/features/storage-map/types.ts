export type SlotStatus = "occupied" | "blocked" | "empty";

export type OccupancyLine = {
  client: string;
  sku: string;
  description: string;
  quantity: number;
};

export type OccupiedSlot = {
  code: string;
  aisleId: string;
  column: number;
  level: string;
  lines: OccupancyLine[];
  dominantClient?: string;
  multiSku?: boolean;
};

export type AisleClientShare = {
  client: string;
  locations: number;
  pct: number;
};

export type AisleLevelShare = {
  level: string;
  locations: number;
  occupied: number;
  pct: number;
};

export type AisleOccupancy = {
  id: string;
  locations: number;
  occupied: number;
  occupancyPct: number;
  levels: AisleLevelShare[];
  clients: AisleClientShare[];
};

export type WarehouseOccupancy = {
  etlDate: string | null;
  occupiedCount: number;
  occupancyPct?: number | null;
  freeCount?: number | null;
  rackCount?: number | null;
  multiSkuCount?: number | null;
  clients?: Array<{ client: string; locations: number }>;
  aisles: AisleOccupancy[];
  slots: OccupiedSlot[];
};

export type Vec3 = {
  x: number;
  y: number;
  z: number;
};

export type LayoutPoint = {
  x: number;
  z: number;
};

export type SlotSize = {
  width: number;
  depth: number;
  height: number;
};

export type AisleOrientation = "x" | "z";

export type AisleLayout = {
  id: string;
  origin: LayoutPoint;
  orientation: AisleOrientation;
  columns: number;
  levels: string[];
};

export type FloorZoneLayout = {
  name: string;
  position: LayoutPoint;
  rows: number;
  columns: number;
  stackHeight: number;
};

export type WarehouseLayout = {
  building: {
    width: number;
    depth: number;
  };
  slot: SlotSize;
  aisles: AisleLayout[];
  floorZones: FloorZoneLayout[];
};

/** Rack aisle derived from the stored Mintsoft location catalog. */
export type CatalogAisle = {
  id: string;
  columns: number;
  levels: string[];
  locationCount: number;
};

export type WarehouseLocationCatalog = {
  warehouseId: number;
  capturedAt: string | null;
  locationCount: number;
  rackLocationCount: number;
  aisles: CatalogAisle[];
};

export type StorageLocation = {
  code: string;
  aisleId: string;
  column: number;
  level: string;
  status: SlotStatus;
  sku: string;
  description: string;
  quantity: number;
};

export type RackMetrics = {
  upright: number;
  slotsPerBay: number;
  bayInner: number;
  pitch: number;
  beams: string[];
  beamCount: number;
  rackHeight: number;
  length: number;
  depth: number;
  yaw: number;
};

export type AisleBounds = {
  x0: number;
  x1: number;
  z0: number;
  z1: number;
};
