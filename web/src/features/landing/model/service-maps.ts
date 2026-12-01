import type { DotTarget } from "@/features/landing/model/dot-shapes";
import { US_STATE_RINGS } from "@/features/landing/model/us-outline";

type Ring = ReadonlyArray<readonly [number, number]>;
type Bounds = readonly [number, number, number, number];

export type MapFrameId = "fl" | "us" | "na";

export type MapPoint = { x: number; y: number };

export type MapLayout = {
  points: DotTarget[];
  radius: number;
  project: (lon: number, lat: number) => MapPoint;
};

export type LabelOffset = { dx: number; dy: number };

/** Por validar con Transporte: ciudades, paradas, puertos y cruces. */
export type NamedPoint = {
  nameKey: string;
  lon: number;
  lat: number;
  label?: LabelOffset;
  /** Solo cuando el nombre en español no cabe en la posición compartida. */
  labelEs?: LabelOffset;
};

export type HubCity = NamedPoint & { northeast?: boolean };

export type Port = NamedPoint & { inland?: { lon: number; lat: number } };

export type CrossingLane = NamedPoint & { crossing: { lon: number; lat: number }; bend: number };

export type MapPattern =
  | { kind: "hub"; cities: HubCity[] }
  | { kind: "multiStop"; routes: NamedPoint[][] }
  | { kind: "ports"; ports: Port[]; insetKeys: string[] }
  | { kind: "crossing"; lanes: CrossingLane[] };

export type ServiceIcon = "pin" | "truck" | "layers" | "ship" | "route";

export type LegendSymbol = "yellowDot" | "yellowLine" | "ring" | "square" | "whiteDot" | "diamond";

export type LegendItem = { symbol: LegendSymbol; labelKey: string };

export type ServiceMap = {
  id: "local" | "ftl" | "ltl" | "dray" | "cross";
  frame: MapFrameId;
  icon: ServiceIcon;
  nameKey: string;
  textKey: string;
  scopeKey: string;
  tagKeys: string[];
  legend: LegendItem[];
  hubLabel: LabelOffset | null;
  pattern: MapPattern;
};

export const MAP_VIEW = { width: 720, height: 470 } as const;

export const MAP_HUB = { lon: -80.336, lat: 25.857, labelKey: "landing.stage.transport.hub" };

const place = "landing.stage.transport.places";
const base = "landing.stage.transport.services";

const p = (slug: string, lon: number, lat: number, label?: LabelOffset, labelEs?: LabelOffset): NamedPoint => ({
  nameKey: `${place}.${slug}`,
  lon,
  lat,
  label,
  labelEs,
});

export const SERVICE_MAPS: ServiceMap[] = [
  {
    id: "local",
    frame: "fl",
    icon: "pin",
    nameKey: `${base}.local.name`,
    textKey: `${base}.local.text`,
    scopeKey: `${base}.local.scope`,
    tagKeys: ["van", "truck26", "trailer", "flatbed"].map((key) => `${base}.local.tags.${key}`),
    legend: [
      { symbol: "yellowDot", labelKey: `${base}.local.legend.motion` },
      { symbol: "ring", labelKey: `${base}.local.legend.destination` },
    ],
    hubLabel: { dx: -18, dy: 5 },
    pattern: {
      kind: "hub",
      cities: [
        p("orlando", -81.38, 28.54, { dx: 10, dy: 5 }),
        p("tampa", -82.46, 27.95, { dx: -10, dy: 5 }),
        p("jacksonville", -81.66, 30.33, { dx: 12, dy: -4 }),
        p("tallahassee", -84.28, 30.44, { dx: 0, dy: 24 }),
        p("fortMyers", -81.87, 26.64, { dx: -10, dy: 5 }),
        p("westPalm", -80.053, 26.715, { dx: 10, dy: 5 }),
      ],
    },
  },
  {
    id: "ftl",
    frame: "us",
    icon: "truck",
    nameKey: `${base}.ftl.name`,
    textKey: `${base}.ftl.text`,
    scopeKey: `${base}.ftl.scope`,
    tagKeys: ["dryVan", "reefer", "flatbed", "stepDeck"].map((key) => `${base}.ftl.tags.${key}`),
    legend: [
      { symbol: "yellowLine", labelKey: `${base}.ftl.legend.lanes` },
      { symbol: "ring", labelKey: `${base}.ftl.legend.destination` },
    ],
    hubLabel: { dx: -18, dy: 14 },
    pattern: {
      kind: "hub",
      cities: [
        { ...p("boston", -71.06, 42.36, { dx: 28, dy: -22 }), northeast: true },
        { ...p("hartford", -72.68, 41.77, { dx: 46, dy: 8 }), northeast: true },
        { ...p("newYorkNewark", -74.1, 40.72, { dx: 26, dy: 18 }), northeast: true },
        { ...p("philadelphia", -75.16, 39.95, { dx: 32, dy: 30 }), northeast: true },
        p("charlotte", -80.84, 35.23, { dx: 22, dy: 24 }),
        p("atlanta", -84.39, 33.75, { dx: -10, dy: 5 }),
        p("nashville", -86.78, 36.16, { dx: -10, dy: 5 }),
        p("chicago", -87.63, 41.88, { dx: -10, dy: 5 }),
        p("dallas", -96.8, 32.78, { dx: -10, dy: 5 }),
        p("houston", -95.37, 29.76, { dx: -10, dy: 16 }),
      ],
    },
  },
  {
    id: "ltl",
    frame: "us",
    icon: "layers",
    nameKey: `${base}.ltl.name`,
    textKey: `${base}.ltl.text`,
    scopeKey: `${base}.ltl.scope`,
    tagKeys: ["pallets", "skids", "crates", "boxes"].map((key) => `${base}.ltl.tags.${key}`),
    legend: [
      { symbol: "yellowLine", labelKey: `${base}.ltl.legend.shared` },
      { symbol: "square", labelKey: `${base}.ltl.legend.stop` },
    ],
    hubLabel: { dx: -18, dy: 14 },
    pattern: {
      kind: "multiStop",
      routes: [
        [
          p("jacksonville", -81.66, 30.33, { dx: 12, dy: 5 }),
          p("savannah", -81.1, 32.08, { dx: 12, dy: 5 }),
          p("charlotte", -80.84, 35.23, { dx: 24, dy: 18 }),
          p("richmond", -77.44, 37.54, { dx: 26, dy: 12 }),
          p("philadelphia", -75.16, 39.95, { dx: 30, dy: 16 }),
          p("newYorkNewark", -74.1, 40.72, { dx: 32, dy: 4 }),
          p("boston", -71.06, 42.36, { dx: 12, dy: -6 }),
        ],
        [
          p("atlanta", -84.39, 33.75, { dx: -10, dy: 5 }),
          p("nashville", -86.78, 36.16, { dx: -10, dy: 5 }),
          p("chicago", -87.63, 41.88, { dx: -10, dy: 5 }),
        ],
        [
          p("mobile", -88.04, 30.69, { dx: -2, dy: -12 }),
          p("houston", -95.37, 29.76, { dx: -10, dy: 16 }),
          p("dallas", -96.8, 32.78, { dx: -10, dy: 5 }),
        ],
      ],
    },
  },
  {
    id: "dray",
    frame: "us",
    icon: "ship",
    nameKey: `${base}.dray.name`,
    textKey: `${base}.dray.text`,
    scopeKey: `${base}.dray.scope`,
    tagKeys: ["c20", "c40", "highCube", "flatRack"].map((key) => `${base}.dray.tags.${key}`),
    legend: [
      { symbol: "yellowDot", labelKey: `${base}.dray.legend.port` },
      { symbol: "yellowLine", labelKey: `${base}.dray.legend.move` },
      { symbol: "whiteDot", labelKey: `${base}.dray.legend.inland` },
    ],
    hubLabel: null,
    pattern: {
      kind: "ports",
      insetKeys: [`${place}.anchorage`, `${place}.honolulu`],
      ports: [
        { ...p("seattle", -122.4, 47.4, { dx: 10, dy: -6 }), inland: { lon: -119.5, lat: 47.2 } },
        { ...p("portlandOr", -122.7, 45.6, { dx: 10, dy: 17 }), inland: { lon: -119.7, lat: 45.5 } },
        { ...p("oakland", -122.3, 37.8, { dx: 10, dy: 17 }), inland: { lon: -119.2, lat: 38.2 } },
        p("stockton", -121.3, 37.95),
        { ...p("losAngeles", -118.2, 33.8, { dx: 10, dy: 18 }), inland: { lon: -116.6, lat: 35 } },
        p("hueneme", -119.2, 34.15),
        { ...p("houston", -94.98, 29.7, { dx: -12, dy: 5 }), inland: { lon: -96.6, lat: 31.2 } },
        p("freeport", -95.3, 28.95),
        { ...p("newOrleans", -90.07, 29.94, { dx: -8, dy: 36 }), inland: { lon: -91, lat: 32 } },
        p("gulfport", -89.1, 30.36),
        { ...p("mobile", -88.04, 30.69, { dx: 16, dy: -6 }), inland: { lon: -87.4, lat: 32.4 } },
        p("panamaCity", -85.7, 30.15),
        p("tampaBay", -82.45, 27.9, { dx: -10, dy: 5 }),
        p("portManatee", -82.56, 27.64),
        p("portMiami", -80.17, 25.77, { dx: 14, dy: 18 }),
        p("portEverglades", -80.12, 26.09, { dx: 14, dy: 2 }),
        p("palmBeach", -80.05, 26.77, { dx: 14, dy: -10 }),
        { ...p("jacksonville", -81.6, 30.35, { dx: 12, dy: 5 }), inland: { lon: -83, lat: 31 } },
        { ...p("savannah", -81.1, 32.08, { dx: 20, dy: 13 }), inland: { lon: -83, lat: 33.2 } },
        { ...p("charleston", -79.93, 32.78, { dx: 12, dy: 3 }), inland: { lon: -81.5, lat: 34.3 } },
        { ...p("wilmingtonNc", -77.95, 34.2, { dx: 12, dy: 5 }), inland: { lon: -79.6, lat: 35.4 } },
        { ...p("norfolk", -76.3, 36.9, { dx: 12, dy: 5 }), inland: { lon: -78.2, lat: 37.6 } },
        { ...p("baltimore", -76.55, 39.25, { dx: 24, dy: 20 }), inland: { lon: -78.3, lat: 40 } },
        p("philadelphia", -75.14, 39.9, { dx: 28, dy: 12 }),
        p("wilmingtonDe", -75.53, 39.73),
        { ...p("newYorkNj", -74.1, 40.67, { dx: 26, dy: 4 }, { dx: 15, dy: 4 }), inland: { lon: -75.8, lat: 41.8 } },
        p("boston", -71.03, 42.34, { dx: 12, dy: 5 }),
        p("portlandMe", -70.25, 43.65, { dx: 12, dy: 5 }),
      ],
    },
  },
  {
    id: "cross",
    frame: "na",
    icon: "route",
    nameKey: `${base}.cross.name`,
    textKey: `${base}.cross.text`,
    scopeKey: `${base}.cross.scope`,
    tagKeys: ["canada", "unitedStates", "mexico"].map((key) => `${base}.cross.tags.${key}`),
    legend: [
      { symbol: "diamond", labelKey: `${base}.cross.legend.crossing` },
      { symbol: "ring", labelKey: `${base}.cross.legend.destination` },
    ],
    hubLabel: { dx: 16, dy: 5 },
    pattern: {
      kind: "crossing",
      lanes: [
        { ...p("toronto", -79.38, 43.65, { dx: -12, dy: -6 }), crossing: { lon: -83.05, lat: 42.33 }, bend: 0.4 },
        { ...p("montreal", -73.57, 45.5, { dx: 12, dy: 0 }), crossing: { lon: -78.9, lat: 42.9 }, bend: 0.4 },
        { ...p("monterrey", -100.3, 25.67, { dx: -10, dy: 5 }), crossing: { lon: -99.5, lat: 27.5 }, bend: -0.4 },
        { ...p("guadalajara", -103.35, 20.67, { dx: -10, dy: 5 }), crossing: { lon: -99.5, lat: 27.5 }, bend: -0.4 },
        { ...p("mexicoCity", -99.13, 19.43, { dx: 12, dy: 8 }), crossing: { lon: -99.5, lat: 27.5 }, bend: -0.4 },
      ],
    },
  },
];

const CA: Ring = [[-123, 49], [-95.2, 49], [-89.6, 48], [-88.4, 48.3], [-84.6, 46.5], [-82.5, 45.3], [-82.4, 43], [-83, 42.3], [-82.4, 42], [-79, 42.9], [-79.2, 43.4], [-76.5, 44.2], [-74.7, 45], [-70.9, 45.3], [-69.2, 47.4], [-67.8, 47.1], [-67, 44.8], [-65.5, 43.6], [-63, 44.6], [-60, 45.8], [-60, 49], [-66, 50.2], [-75, 53], [-79, 55], [-95, 57.5], [-131, 57.5], [-131, 54.5], [-125.5, 50], [-123, 49]];
const MX: Ring = [[-117.1, 32.5], [-114.7, 32.7], [-111, 31.3], [-108.2, 31.3], [-106.5, 31.8], [-104.5, 29.6], [-103.1, 29], [-101.4, 29.8], [-99.5, 27.5], [-97.4, 25.9], [-97.7, 24], [-97.4, 22], [-96, 19.3], [-94.5, 18.2], [-92, 18.6], [-90.5, 19.8], [-90.3, 21], [-87, 21.5], [-87.5, 18.5], [-88.2, 18], [-89.1, 17.8], [-91.4, 17.3], [-92.2, 14.6], [-94.5, 16.2], [-96.5, 15.7], [-98.5, 16.3], [-101.5, 17.6], [-105.5, 20.5], [-105.3, 22.5], [-107.5, 24.5], [-109.4, 25.5], [-110.9, 27.9], [-112.8, 30.2], [-113, 31.2], [-114.8, 31.8], [-114, 30], [-112, 26.5], [-109.9, 22.9], [-110.3, 24.2], [-112.2, 26], [-114.1, 28], [-115.7, 29.8], [-117.1, 32.5]];

function contains(ring: Ring, lon: number, lat: number) {
  let inside = false;
  for (let index = 0, previous = ring.length - 1; index < ring.length; previous = index, index += 1) {
    const [x1, y1] = ring[index];
    const [x2, y2] = ring[previous];
    if ((y1 > lat) !== (y2 > lat) && lon < ((x2 - x1) * (lat - y1)) / (y2 - y1) + x1) inside = !inside;
  }
  return inside;
}

const FLORIDA = US_STATE_RINGS.find((ring) => ring.state === "Florida")?.ring ?? [];

function inUnitedStates(lon: number, lat: number) {
  return US_STATE_RINGS.some((ring) => contains(ring.ring, lon, lat));
}

function inFlorida(lon: number, lat: number) {
  return contains(FLORIDA, lon, lat);
}

function inNorthAmerica(lon: number, lat: number) {
  return inUnitedStates(lon, lat) || contains(CA, lon, lat) || contains(MX, lon, lat);
}

function layout(
  bounds: Bounds,
  inside: (lon: number, lat: number) => boolean,
  stepLat: number,
  stepLon: number,
  usableWidth: number,
  originX: number | null,
): MapLayout {
  const [west, east, south, north] = bounds;
  const cosine = Math.cos(((south + north) / 2) * (Math.PI / 180));
  const width = (east - west) * cosine;
  const height = north - south;
  const scale = Math.min(usableWidth / width, 440 / height);
  const startX = originX ?? (MAP_VIEW.width - width * scale) / 2;
  const originY = (MAP_VIEW.height - height * scale) / 2;
  const project = (lon: number, lat: number): MapPoint => ({
    x: startX + (lon - west) * cosine * scale,
    y: originY + (north - lat) * scale,
  });
  const points: DotTarget[] = [];
  for (let lat = north - stepLat / 2; lat > south; lat -= stepLat) {
    for (let lon = west + stepLon / 2; lon < east; lon += stepLon) {
      if (!inside(lon, lat)) continue;
      const point = project(lon, lat);
      points.push({ x: point.x, y: point.y, alpha: 0.36, tone: "w" });
    }
  }
  return { points, radius: Math.min(2.6, stepLat * scale * 0.28), project };
}

const layouts = new Map<MapFrameId, MapLayout>();

export function mapLayout(frame: MapFrameId): MapLayout {
  const cached = layouts.get(frame);
  if (cached) return cached;
  const next = frame === "fl"
    ? layout([-87.7, -79.8, 24.4, 31.1], inFlorida, 0.1, 0.112, 680, null)
    : frame === "us"
      ? layout([-125, -66.5, 24.3, 49.6], inUnitedStates, 0.7, 0.88, 612, 4)
      : layout([-131, -59, 14, 57.5], inNorthAmerica, 0.98, 1.2, 680, null);
  layouts.set(frame, next);
  return next;
}

/** `factor` controla la dirección y la curvatura. */
export function curvedSegment(from: MapPoint, to: MapPoint, factor: number) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy) || 1;
  const bend = Math.min(60, length * 0.18) * factor;
  const cx = (from.x + to.x) / 2 - (dy / length) * bend;
  const cy = (from.y + to.y) / 2 + (dx / length) * bend;
  return `Q${cx} ${cy} ${to.x} ${to.y}`;
}

export function servicePlaces(service: ServiceMap): string[] {
  if (service.pattern.kind === "hub") return service.pattern.cities.map((city) => city.nameKey);
  if (service.pattern.kind === "multiStop") return service.pattern.routes.flat().map((stop) => stop.nameKey);
  if (service.pattern.kind === "ports") return [...service.pattern.ports.map((port) => port.nameKey), ...service.pattern.insetKeys];
  return service.pattern.lanes.map((lane) => lane.nameKey);
}
