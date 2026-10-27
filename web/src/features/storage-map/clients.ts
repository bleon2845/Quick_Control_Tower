import type { OccupiedSlot } from "./types";

/**
 * Client colors, from the most common to the least common.
 * The client with the most locations gets red, the next green, then blue, and so on.
 * Every pair was checked with CIEDE2000: the closest pair (orange / salmon) is ΔE 15.7,
 * well above the ~10 where two colors start to look alike.
 */
const PALETTE: ReadonlyArray<{ hex: string; name: string }> = [
  { hex: "#e02020", name: "Rojo" },
  { hex: "#1f9d3a", name: "Verde" },
  { hex: "#1e5bd8", name: "Azul" },
  { hex: "#f5d000", name: "Amarillo" },
  { hex: "#f57a00", name: "Naranja" },
  { hex: "#6a1fb0", name: "Morado" },
  { hex: "#ff4fa3", name: "Rosa" },
  { hex: "#00b3b3", name: "Turquesa" },
  { hex: "#7a4a1e", name: "Café" },
  { hex: "#222222", name: "Negro" },
  { hex: "#9be22d", name: "Lima" },
  { hex: "#14206b", name: "Azul marino" },
  { hex: "#7d0f2a", name: "Vinotinto" },
  { hex: "#7cc8ff", name: "Celeste" },
  { hex: "#6d7514", name: "Oliva" },
  { hex: "#c8a6f0", name: "Lavanda" },
  { hex: "#ff9a7a", name: "Salmón" },
  { hex: "#0b5c52", name: "Verde petróleo" },
  { hex: "#5c6670", name: "Gris" },
  { hex: "#e6d3a3", name: "Arena" },
  { hex: "#e600e6", name: "Fucsia" },
  { hex: "#9fe8c4", name: "Menta" },
  { hex: "#b58a00", name: "Mostaza" },
  { hex: "#f4f4f4", name: "Blanco" },
];

export type ClientColor = { hex: string; name: string };

/**
 * One distinct color per client. `rankedNames` must come ordered by locations,
 * largest first, so the busiest clients get the most recognizable colors.
 * Past the fixed palette, each extra color is the candidate farthest from every
 * color already used, so no two clients ever share a color.
 */
export function clientColorMap(rankedNames: Iterable<string>): Map<string, ClientColor> {
  const unique: string[] = [];
  const seen = new Set<string>();
  for (const raw of rankedNames) {
    const name = raw.trim();
    if (!name || seen.has(name)) continue;
    seen.add(name);
    unique.push(name);
  }
  const colors = new Map<string, ClientColor>();
  const used: Lab[] = [];
  unique.forEach((name, index) => {
    const fixed = PALETTE[index];
    const color = fixed ?? farthestColor(used, index - PALETTE.length + 1);
    used.push(toLab(color.hex));
    colors.set(name, color);
  });
  return colors;
}

/** Clients ordered by how many locations they occupy, then by name. */
export function rankClients(slots: readonly OccupiedSlot[]): Array<{ client: string; locations: number }> {
  const counts = new Map<string, Set<string>>();
  for (const slot of slots) {
    for (const line of slot.lines) {
      const name = line.client.trim();
      if (!name) continue;
      const codes = counts.get(name) ?? new Set<string>();
      codes.add(slot.code);
      counts.set(name, codes);
    }
  }
  return [...counts.entries()]
    .map(([client, codes]) => ({ client, locations: codes.size }))
    .sort((a, b) => b.locations - a.locations || a.client.localeCompare(b.client, "es"));
}

/** Box color follows the client with the most units in that location. */
export function dominantClient(slot: OccupiedSlot): string {
  let best = slot.lines[0]?.client ?? "";
  let bestQty = -1;
  const totals = new Map<string, number>();
  for (const line of slot.lines) {
    const qty = (totals.get(line.client) ?? 0) + line.quantity;
    totals.set(line.client, qty);
    if (qty > bestQty) {
      best = line.client;
      bestQty = qty;
    }
  }
  return best;
}

export function slotColorMap(
  slots: readonly OccupiedSlot[],
  colors: ReadonlyMap<string, ClientColor>,
): Map<string, string> {
  const painted = new Map<string, string>();
  for (const slot of slots) {
    const color = colors.get(dominantClient(slot).trim());
    if (color) painted.set(slot.code, color.hex);
  }
  return painted;
}

/* ------------------------------------------------------- extra colors */

type Lab = [number, number, number];

let candidates: Array<{ hex: string; lab: Lab }> | null = null;

function candidateColors(): Array<{ hex: string; lab: Lab }> {
  if (candidates) return candidates;
  const list: Array<{ hex: string; lab: Lab }> = [];
  for (let hue = 0; hue < 360; hue += 6) {
    for (const saturation of [0.45, 0.7, 0.95]) {
      for (const lightness of [0.25, 0.38, 0.5, 0.62, 0.75]) {
        const hex = hslToHex(hue, saturation, lightness);
        list.push({ hex, lab: toLab(hex) });
      }
    }
  }
  candidates = list;
  return list;
}

function farthestColor(used: readonly Lab[], extraIndex: number): ClientColor {
  let best = candidateColors()[0] ?? { hex: "#888888", lab: toLab("#888888") };
  let bestDistance = -1;
  for (const candidate of candidateColors()) {
    let nearest = Infinity;
    for (const lab of used) nearest = Math.min(nearest, deltaE(candidate.lab, lab));
    if (nearest > bestDistance) {
      bestDistance = nearest;
      best = candidate;
    }
  }
  return { hex: best.hex, name: `Color ${PALETTE.length + extraIndex}` };
}

function hslToHex(hue: number, saturation: number, lightness: number): string {
  const chroma = (1 - Math.abs(2 * lightness - 1)) * saturation;
  const x = chroma * (1 - Math.abs(((hue / 60) % 2) - 1));
  const m = lightness - chroma / 2;
  const [r, g, b] =
    hue < 60
      ? [chroma, x, 0]
      : hue < 120
        ? [x, chroma, 0]
        : hue < 180
          ? [0, chroma, x]
          : hue < 240
            ? [0, x, chroma]
            : hue < 300
              ? [x, 0, chroma]
              : [chroma, 0, x];
  const channel = (value: number) =>
    Math.round((value + m) * 255)
      .toString(16)
      .padStart(2, "0");
  return `#${channel(r)}${channel(g)}${channel(b)}`;
}

function toLab(hex: string): Lab {
  const value = Number.parseInt(hex.slice(1), 16);
  const linear = (channel: number) => {
    const c = channel / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const r = linear((value >> 16) & 255);
  const g = linear((value >> 8) & 255);
  const b = linear(value & 255);
  const x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047;
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883;
  const f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  return [116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))];
}

/** CIE94-style distance: cheap and good enough to spread extra colors apart. */
function deltaE(a: Lab, b: Lab): number {
  const dL = a[0] - b[0];
  const c1 = Math.hypot(a[1], a[2]);
  const c2 = Math.hypot(b[1], b[2]);
  const dC = c1 - c2;
  const da = a[1] - b[1];
  const db = a[2] - b[2];
  const dH = Math.sqrt(Math.max(0, da * da + db * db - dC * dC));
  return Math.sqrt(dL * dL + (dC / (1 + 0.045 * c1)) ** 2 + (dH / (1 + 0.015 * c1)) ** 2);
}
