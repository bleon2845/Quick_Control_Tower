import type { ServiceMap } from "@/features/landing/model/service-maps";

export type MobileName = {
  slug: string;
  dx: number;
  dy: number;
  en?: string;
  es?: string;
};

type HubOffset = readonly [number, number] | null;

const local: MobileName[] = [
  { slug: "jacksonville", dx: 14, dy: 6 },
  { slug: "orlando", dx: 14, dy: 10 },
  { slug: "tampa", dx: -14, dy: 10 },
];

const ftl: MobileName[] = [
  { slug: "boston", dx: 16, dy: -8 },
  { slug: "newYorkNewark", dx: 26, dy: 30, en: "New York", es: "Nueva York" },
  { slug: "chicago", dx: -14, dy: 10 },
  { slug: "dallas", dx: -14, dy: 10 },
];

const ltl: MobileName[] = [
  { slug: "boston", dx: 16, dy: -8 },
  { slug: "newYorkNewark", dx: 26, dy: 30, en: "New York", es: "Nueva York" },
  { slug: "atlanta", dx: -14, dy: 10 },
  { slug: "houston", dx: -12, dy: 34 },
];

const dray: MobileName[] = [
  { slug: "seattle", dx: 14, dy: -10, en: "Seattle", es: "Seattle" },
  { slug: "losAngeles", dx: 12, dy: -12, en: "Los Angeles", es: "Los Angeles" },
  { slug: "houston", dx: -14, dy: 10 },
  { slug: "newYorkNj", dx: 20, dy: 12, en: "New York", es: "Nueva York" },
  { slug: "savannah", dx: 18, dy: 12 },
  { slug: "portMiami", dx: 16, dy: 16 },
];

const cross: MobileName[] = [
  { slug: "toronto", dx: -16, dy: -10 },
  { slug: "montreal", dx: 14, dy: 0 },
  { slug: "monterrey", dx: -16, dy: 10 },
  { slug: "mexicoCity", dx: 16, dy: 18 },
];

const NAMES: Record<ServiceMap["id"], MobileName[]> = { local, ftl, ltl, dray, cross };

const HUB: Record<ServiceMap["id"], HubOffset> = {
  local: [-20, 10],
  ftl: [-20, 26],
  ltl: [-20, 26],
  cross: [20, 12],
  dray: null,
};

export const MOBILE_FONT = 29;
export const MOBILE_STROKE = 7;
export const MOBILE_HUB_TEXT = "Medley";

export const MOBILE_INSET = {
  x: 6,
  y: 376,
  width: 236,
  height: 88,
  radius: 12,
  fontSize: 27,
  dotRadius: 7,
  dotX: 28,
  textX: 46,
  rows: [
    { dotY: 403, textY: 413 },
    { dotY: 439, textY: 449 },
  ],
} as const;

export function mobileName(serviceId: ServiceMap["id"], nameKey: string) {
  const slug = nameKey.slice(nameKey.lastIndexOf(".") + 1);
  return NAMES[serviceId].find((item) => item.slug === slug);
}

export function mobileHub(serviceId: ServiceMap["id"]) {
  const offset = HUB[serviceId];
  if (!offset) return null;
  return { dx: offset[0], dy: offset[1], text: MOBILE_HUB_TEXT };
}

export function mobileLabel(name: MobileName, spanish: boolean, fallback: string) {
  if (spanish && name.es) return name.es;
  if (!spanish && name.en) return name.en;
  return fallback;
}
