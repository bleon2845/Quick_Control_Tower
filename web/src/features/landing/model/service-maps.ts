import type { DotTarget } from "@/features/landing/model/dot-shapes";

type Ring = ReadonlyArray<readonly [number, number]>;
type Bounds = readonly number[];

export type MapFrameId = "fl" | "us" | "na" | "sfl";

export type MapPoint = { x: number; y: number };

export type MapLayout = {
  points: DotTarget[];
  radius: number;
  project: (lon: number, lat: number) => MapPoint;
};

export type ServiceCity = { nameKey: string; lon: number; lat: number };

export type ServiceIcon = "package" | "truck" | "route" | "layers";

export type ServiceMap = {
  id: "local" | "ftl" | "cross" | "dray";
  frame: MapFrameId;
  icon: ServiceIcon;
  nameKey: string;
  textKey: string;
  scopeKey: string;
  /** En drayage, las rutas pares van del puerto al hub. */
  inboundEven: boolean;
  /** Por validar: las ciudades de FTL y cross-border son las del mockup hasta confirmar los carriles. */
  cities: ServiceCity[];
};

export const MAP_VIEW = { width: 720, height: 470 } as const;

export const MAP_HUB = { lon: -80.336, lat: 25.857, labelKey: "landing.stage.transport.hub" };

const base = "landing.stage.transport.services";

export const SERVICE_MAPS: ServiceMap[] = [
  {
    id: "local",
    frame: "fl",
    icon: "package",
    nameKey: `${base}.local.name`,
    textKey: `${base}.local.text`,
    scopeKey: `${base}.local.scope`,
    inboundEven: false,
    cities: [
      { nameKey: `${base}.local.cities.orlando`, lon: -81.38, lat: 28.54 },
      { nameKey: `${base}.local.cities.tampa`, lon: -82.46, lat: 27.95 },
      { nameKey: `${base}.local.cities.jacksonville`, lon: -81.66, lat: 30.33 },
      { nameKey: `${base}.local.cities.tallahassee`, lon: -84.28, lat: 30.44 },
      { nameKey: `${base}.local.cities.fortMyers`, lon: -81.87, lat: 26.64 },
      { nameKey: `${base}.local.cities.westPalm`, lon: -80.053, lat: 26.715 },
    ],
  },
  {
    id: "ftl",
    frame: "us",
    icon: "truck",
    nameKey: `${base}.ftl.name`,
    textKey: `${base}.ftl.text`,
    scopeKey: `${base}.ftl.scope`,
    inboundEven: false,
    cities: [
      { nameKey: `${base}.ftl.cities.atlanta`, lon: -84.39, lat: 33.75 },
      { nameKey: `${base}.ftl.cities.charlotte`, lon: -80.84, lat: 35.23 },
      { nameKey: `${base}.ftl.cities.nashville`, lon: -86.78, lat: 36.16 },
      { nameKey: `${base}.ftl.cities.houston`, lon: -95.37, lat: 29.76 },
      { nameKey: `${base}.ftl.cities.dallas`, lon: -96.8, lat: 32.78 },
      { nameKey: `${base}.ftl.cities.chicago`, lon: -87.63, lat: 41.88 },
      { nameKey: `${base}.ftl.cities.newark`, lon: -74.17, lat: 40.73 },
    ],
  },
  {
    id: "cross",
    frame: "na",
    icon: "route",
    nameKey: `${base}.cross.name`,
    textKey: `${base}.cross.text`,
    scopeKey: `${base}.cross.scope`,
    inboundEven: false,
    cities: [
      { nameKey: `${base}.cross.cities.toronto`, lon: -79.38, lat: 43.65 },
      { nameKey: `${base}.cross.cities.montreal`, lon: -73.57, lat: 45.5 },
      { nameKey: `${base}.cross.cities.monterrey`, lon: -100.3, lat: 25.67 },
      { nameKey: `${base}.cross.cities.mexicoCity`, lon: -99.13, lat: 19.43 },
      { nameKey: `${base}.cross.cities.guadalajara`, lon: -103.35, lat: 20.67 },
    ],
  },
  {
    id: "dray",
    frame: "sfl",
    icon: "layers",
    nameKey: `${base}.dray.name`,
    textKey: `${base}.dray.text`,
    scopeKey: `${base}.dray.scope`,
    inboundEven: true,
    cities: [
      { nameKey: `${base}.dray.cities.miami`, lon: -80.165, lat: 25.775 },
      { nameKey: `${base}.dray.cities.everglades`, lon: -80.117, lat: 26.09 },
      { nameKey: `${base}.dray.cities.palm`, lon: -80.05, lat: 26.77 },
    ],
  },
];

const FL: Ring = [[-87.6, 31], [-85, 31], [-84.9, 30.7], [-82.2, 30.57], [-82, 30.75], [-81.45, 30.72], [-81.3, 29.9], [-80.9, 29], [-80.55, 28.4], [-80.35, 27.5], [-80.03, 26.8], [-80.1, 25.8], [-80.4, 25.2], [-81.1, 25.1], [-81.75, 25.95], [-82.1, 26.7], [-82.7, 27.7], [-82.8, 28.2], [-82.7, 28.9], [-83.4, 29.5], [-84, 30.1], [-85, 29.6], [-85.4, 29.7], [-86.2, 30.4], [-87.5, 30.3]];
const SFL: Ring = [[-80.03, 27.2], [-80.03, 26.7], [-80.06, 26.45], [-80.08, 26.3], [-80.1, 26.1], [-80.12, 25.9], [-80.14, 25.78], [-80.2, 25.7], [-80.28, 25.58], [-80.33, 25.4], [-80.45, 25.23], [-80.65, 25.15], [-80.95, 25.13], [-81.1, 25.14], [-81.2, 25.4], [-81.38, 25.8], [-81.6, 25.9], [-81.75, 25.95], [-81.82, 26.15], [-81.9, 26.45], [-82.05, 26.7], [-82.2, 27.2]];
const US: Ring = [[-124.7, 48.4], [-124.1, 46.3], [-124, 43], [-124.4, 40.4], [-123.8, 39], [-122.4, 37.2], [-120.6, 34.6], [-118.4, 34], [-117.1, 32.5], [-114.7, 32.7], [-111, 31.3], [-108.2, 31.3], [-106.5, 31.8], [-104.5, 29.6], [-103.1, 29], [-101.4, 29.8], [-99.5, 27.5], [-97.4, 25.9], [-97.4, 27.8], [-94.7, 29.4], [-93.8, 29.7], [-91, 29.2], [-89.4, 29], [-89.6, 30.2], [-88, 30.4], [-86.5, 30.4], [-85, 29.6], [-84, 30.1], [-83, 29], [-82.7, 27.7], [-81.8, 26], [-81, 25.1], [-80.4, 25.2], [-80.1, 26.5], [-80.6, 28.4], [-81.3, 30], [-81.4, 31.3], [-80.9, 32.1], [-79.2, 33.2], [-77.9, 33.9], [-76.5, 34.7], [-75.5, 35.3], [-76, 36.9], [-75.9, 37.9], [-75, 38.8], [-74, 40.3], [-73.9, 40.8], [-71.9, 41.2], [-70, 41.7], [-70.6, 42.6], [-70.7, 43.1], [-69, 44], [-67, 44.8], [-67.8, 47.1], [-69.2, 47.4], [-70.9, 45.3], [-74.7, 45], [-76.5, 44.2], [-79.2, 43.4], [-79, 42.9], [-82.4, 42], [-83, 42.3], [-82.4, 43], [-82.5, 45.3], [-84.6, 46.5], [-88.4, 48.3], [-89.6, 48], [-95.2, 49], [-123, 49], [-122.8, 48.1]];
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

function layout(bounds: Bounds, inside: (lon: number, lat: number) => boolean, stepLat: number, stepLon: number): MapLayout {
  const [west, east, south, north] = [bounds[0], bounds[1], bounds[2], bounds[3]];
  const cosine = Math.cos(((south + north) / 2) * (Math.PI / 180));
  const width = (east - west) * cosine;
  const height = north - south;
  const scale = Math.min(680 / width, 440 / height);
  const originX = (MAP_VIEW.width - width * scale) / 2;
  const originY = (MAP_VIEW.height - height * scale) / 2;
  const project = (lon: number, lat: number): MapPoint => ({
    x: originX + (lon - west) * cosine * scale,
    y: originY + (north - lat) * scale,
  });
  const points: DotTarget[] = [];
  for (let lat = north - stepLat / 2; lat > south; lat -= stepLat) {
    for (let lon = west + stepLon / 2; lon < east; lon += stepLon) {
      if (!inside(lon, lat)) continue;
      const point = project(lon, lat);
      points.push({ x: point.x, y: point.y, alpha: 0.5 });
    }
  }
  return { points, radius: Math.min(2.6, stepLat * scale * 0.28), project };
}

const inNorthAmerica = (lon: number, lat: number) => contains(US, lon, lat) || contains(CA, lon, lat) || contains(MX, lon, lat);

const layouts = new Map<MapFrameId, MapLayout>();

export function mapLayout(frame: MapFrameId): MapLayout {
  const cached = layouts.get(frame);
  if (cached) return cached;
  const next = frame === "fl"
    ? layout([-87.7, -79.8, 24.4, 31.1], (lon, lat) => contains(FL, lon, lat), 0.1, 0.112)
    : frame === "us"
      ? layout([-125, -66.5, 24.3, 49.6], (lon, lat) => contains(US, lon, lat), 0.58, 0.72)
      : frame === "na"
        ? layout([-131, -59, 14, 57.5], inNorthAmerica, 0.82, 1.01)
        : layout([-81.7, -79.6, 25.1, 26.95], (lon, lat) => contains(SFL, lon, lat), 0.036, 0.04);
  layouts.set(frame, next);
  return next;
}

export function routePath(from: MapPoint, to: MapPoint, index: number) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy) || 1;
  const bend = Math.min(60, length * 0.18) * (index % 2 ? 1 : -1);
  const cx = (from.x + to.x) / 2 - (dy / length) * bend;
  const cy = (from.y + to.y) / 2 + (dx / length) * bend;
  return `M${from.x} ${from.y} Q${cx} ${cy} ${to.x} ${to.y}`;
}
