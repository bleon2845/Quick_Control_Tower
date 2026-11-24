import * as THREE from "three";

/**
 * Procedural canvas textures. No image assets ship with the map, so every surface
 * that needs detail (concrete, cardboard, wood, steel panels) is painted here once.
 */

type Paint = (context: CanvasRenderingContext2D, width: number, height: number) => void;

export function canvasTexture(
  width: number,
  height: number,
  paint: Paint,
  options: { repeat?: [number, number]; srgb?: boolean; anisotropy?: number } = {},
): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (context) paint(context, width, height);
  const texture = new THREE.CanvasTexture(canvas);
  if (options.srgb !== false) texture.colorSpace = THREE.SRGBColorSpace;
  if (options.repeat) {
    texture.wrapS = THREE.RepeatWrapping;
    texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(options.repeat[0], options.repeat[1]);
  }
  texture.anisotropy = options.anisotropy ?? 8;
  texture.needsUpdate = true;
  return texture;
}

/** Deterministic noise so the scene looks the same on every load. */
export function seeded(seed: number): () => number {
  let state = seed >>> 0 || 1;
  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return ((state >>> 0) % 100000) / 100000;
  };
}

function speckle(
  context: CanvasRenderingContext2D,
  width: number,
  height: number,
  count: number,
  colors: string[],
  maxSize: number,
  seed: number,
): void {
  const random = seeded(seed);
  for (let index = 0; index < count; index += 1) {
    context.fillStyle = colors[Math.floor(random() * colors.length)] ?? colors[0] ?? "#000";
    context.globalAlpha = 0.04 + random() * 0.08;
    const size = 1 + random() * maxSize;
    context.fillRect(random() * width, random() * height, size, size);
  }
  context.globalAlpha = 1;
}

/** Polished warehouse slab: soft blotches and saw-cut joints every tile. */
export function concreteTexture(repeatX: number, repeatY: number): THREE.CanvasTexture {
  return canvasTexture(
    512,
    512,
    (context, width, height) => {
      context.fillStyle = "#c4c6c6";
      context.fillRect(0, 0, width, height);
      const random = seeded(17);
      for (let index = 0; index < 60; index += 1) {
        const x = random() * width;
        const y = random() * height;
        const radius = 30 + random() * 90;
        const gradient = context.createRadialGradient(x, y, 0, x, y, radius);
        const tone = random() > 0.5 ? "255,255,255" : "40,40,40";
        gradient.addColorStop(0, `rgba(${tone},0.06)`);
        gradient.addColorStop(1, `rgba(${tone},0)`);
        context.fillStyle = gradient;
        context.fillRect(x - radius, y - radius, radius * 2, radius * 2);
      }
      speckle(context, width, height, 9000, ["#a9acac", "#e2e3e1", "#b7b9b9"], 2, 23);
      context.strokeStyle = "rgba(55,58,60,0.55)";
      context.lineWidth = 2;
      context.strokeRect(1, 1, width - 2, height - 2);
    },
    { repeat: [repeatX, repeatY] },
  );
}

export function asphaltTexture(repeatX: number, repeatY: number): THREE.CanvasTexture {
  return canvasTexture(
    256,
    256,
    (context, width, height) => {
      context.fillStyle = "#a9aeb3";
      context.fillRect(0, 0, width, height);
      speckle(context, width, height, 7000, ["#8f9499", "#bcc0c4", "#9ca1a6"], 2, 31);
    },
    { repeat: [repeatX, repeatY] },
  );
}

export function grassTexture(repeatX: number, repeatY: number): THREE.CanvasTexture {
  return canvasTexture(
    256,
    256,
    (context, width, height) => {
      context.fillStyle = "#4f6b3a";
      context.fillRect(0, 0, width, height);
      speckle(context, width, height, 9000, ["#3c5a2b", "#6a8a4a", "#2f4722"], 3, 41);
    },
    { repeat: [repeatX, repeatY] },
  );
}

/** Ribbed sandwich panel for the outer walls. */
export function wallPanelTexture(repeatX: number, repeatY: number): THREE.CanvasTexture {
  return canvasTexture(
    256,
    256,
    (context, width, height) => {
      context.fillStyle = "#d9dde1";
      context.fillRect(0, 0, width, height);
      for (let x = 0; x < width; x += 16) {
        const gradient = context.createLinearGradient(x, 0, x + 16, 0);
        gradient.addColorStop(0, "rgba(255,255,255,0.35)");
        gradient.addColorStop(0.5, "rgba(120,128,136,0.18)");
        gradient.addColorStop(1, "rgba(255,255,255,0.1)");
        context.fillStyle = gradient;
        context.fillRect(x, 0, 16, height);
      }
      context.fillStyle = "rgba(90,98,108,0.55)";
      context.fillRect(0, height - 3, width, 3);
      speckle(context, width, height, 1500, ["#b8bec4"], 2, 53);
    },
    { repeat: [repeatX, repeatY] },
  );
}

/** Corrugated metal deck seen from below. */
export function ceilingTexture(repeatX: number, repeatY: number): THREE.CanvasTexture {
  return canvasTexture(
    128,
    128,
    (context, width, height) => {
      context.fillStyle = "#59636f";
      context.fillRect(0, 0, width, height);
      for (let x = 0; x < width; x += 16) {
        context.fillStyle = "rgba(20,26,34,0.45)";
        context.fillRect(x, 0, 5, height);
        context.fillStyle = "rgba(200,210,220,0.12)";
        context.fillRect(x + 8, 0, 3, height);
      }
    },
    { repeat: [repeatX, repeatY] },
  );
}

export function rollDoorTexture(): THREE.CanvasTexture {
  return canvasTexture(128, 256, (context, width, height) => {
    context.fillStyle = "#c9ced3";
    context.fillRect(0, 0, width, height);
    for (let y = 0; y < height; y += 12) {
      const gradient = context.createLinearGradient(0, y, 0, y + 12);
      gradient.addColorStop(0, "#eef1f3");
      gradient.addColorStop(0.6, "#b9bfc5");
      gradient.addColorStop(1, "#8d949b");
      context.fillStyle = gradient;
      context.fillRect(0, y, width, 12);
    }
    context.fillStyle = "#3a3f45";
    context.fillRect(width / 2 - 12, height - 18, 24, 6);
  });
}

/**
 * Two cartons side by side with a tape seam and a shipping label.
 * "neutral" is a light grey board so a client color tints it without turning muddy.
 */
export function cartonTexture(tone: "kraft" | "neutral" = "kraft"): THREE.CanvasTexture {
  const kraft = tone === "kraft";
  return canvasTexture(256, 256, (context, width, height) => {
    context.fillStyle = kraft ? "#c79a62" : "#f2f2f2";
    context.fillRect(0, 0, width, height);
    speckle(context, width, height, 2500, kraft ? ["#a87c46", "#d8b07c"] : ["#d6d6d6", "#ffffff"], 2, 61);
    const shade = context.createLinearGradient(0, 0, 0, height);
    shade.addColorStop(0, "rgba(255,255,255,0.10)");
    shade.addColorStop(1, kraft ? "rgba(60,35,10,0.18)" : "rgba(0,0,0,0.08)");
    context.fillStyle = shade;
    context.fillRect(0, 0, width, height);
    const seam = kraft ? "rgba(80,50,20," : "rgba(0,0,0,";
    context.fillStyle = `${seam}0.45)`;
    context.fillRect(width / 2 - 2, 0, 4, height);
    context.fillStyle = `${seam}0.3)`;
    context.fillRect(0, 0, width, 3);
    context.fillRect(0, height - 3, width, 3);
    context.fillRect(0, 0, 3, height);
    context.fillRect(width - 3, 0, 3, height);
    context.fillStyle = kraft ? "rgba(210,180,130,0.85)" : "rgba(255,255,255,0.35)";
    context.fillRect(0, 18, width, 22);
    for (const left of [24, width / 2 + 24]) {
      context.fillStyle = "#f4f1ea";
      context.fillRect(left, 120, 72, 46);
      context.fillStyle = "#2a2a2a";
      for (let bar = 0; bar < 18; bar += 1) {
        const barWidth = bar % 3 === 0 ? 3 : 1.5;
        context.fillRect(left + 6 + bar * 3.4, 128, barWidth, 22);
      }
      context.fillRect(left + 6, 154, 40, 3);
    }
  });
}

/** Pallet top: deck boards with gaps between them. */
export function palletTexture(): THREE.CanvasTexture {
  return canvasTexture(128, 128, (context, width, height) => {
    context.fillStyle = "#4a3726";
    context.fillRect(0, 0, width, height);
    const boards = 7;
    const board = height / boards;
    for (let index = 0; index < boards; index += 1) {
      context.fillStyle = index % 2 === 0 ? "#c9a375" : "#bf976a";
      context.fillRect(0, index * board + 2, width, board - 5);
    }
    speckle(context, width, height, 1200, ["#8a6a45", "#e0c091"], 2, 71);
  });
}

/** Galvanized wire decking. Transparent between the wires. */
export function wireDeckTexture(): THREE.CanvasTexture {
  const texture = canvasTexture(
    128,
    128,
    (context, width, height) => {
      context.clearRect(0, 0, width, height);
      context.strokeStyle = "#b8c0c8";
      context.lineWidth = 3;
      for (let x = 4; x < width; x += 16) {
        context.beginPath();
        context.moveTo(x, 0);
        context.lineTo(x, height);
        context.stroke();
      }
      context.lineWidth = 5;
      for (let y = 10; y < height; y += 40) {
        context.beginPath();
        context.moveTo(0, y);
        context.lineTo(width, y);
        context.stroke();
      }
    },
    { repeat: [3, 3] },
  );
  return texture;
}

const QUICK_LOGO_SRC = "/images/quick-us-logo.png";
const QUICK_GOLD = "#e3b04b";
/** The logo file reads "Quick.us"; trucks show only "Quick", so the ".us" is cropped off. */
const QUICK_WORD_FRACTION = 866 / 1090;
let logoImage: Promise<HTMLImageElement> | null = null;

function loadQuickLogo(): Promise<HTMLImageElement> {
  logoImage ??= new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Quick logo did not load"));
    image.src = QUICK_LOGO_SRC;
  });
  return logoImage;
}

/**
 * The Quick logo is white letters with a gold bolt. On light paint the letters
 * are recolored dark so the logo still reads; the bolt keeps its gold.
 */
function drawQuickLogo(
  context: CanvasRenderingContext2D,
  image: HTMLImageElement,
  x: number,
  y: number,
  height: number,
  dark: boolean,
): void {
  const sourceWidth = image.naturalWidth * QUICK_WORD_FRACTION;
  const width = (sourceWidth / image.naturalHeight) * height;
  if (!dark) {
    context.drawImage(image, 0, 0, sourceWidth, image.naturalHeight, x, y, width, height);
    return;
  }
  const scratch = document.createElement("canvas");
  scratch.width = Math.ceil(width);
  scratch.height = Math.ceil(height);
  const ink = scratch.getContext("2d");
  if (!ink) return;
  ink.drawImage(image, 0, 0, sourceWidth, image.naturalHeight, 0, 0, width, height);
  const pixels = ink.getImageData(0, 0, scratch.width, scratch.height);
  const data = pixels.data;
  for (let index = 0; index < data.length; index += 4) {
    const blue = data[index + 2] ?? 0;
    // White letters have a high blue channel; the gold bolt does not.
    if (blue > 150) {
      data[index] = 22;
      data[index + 1] = 22;
      data[index + 2] = 22;
    }
  }
  ink.putImageData(pixels, 0, 0);
  context.drawImage(scratch, x, y);
}

export type QuickLivery = "black" | "white";

/** Trailer side in Quick colors. The logo is painted in when the image arrives. */
export function quickTrailerTexture(livery: QuickLivery): THREE.CanvasTexture {
  const black = livery === "black";
  const texture = canvasTexture(1024, 256, (context, width, height) => {
    context.fillStyle = black ? "#16171a" : "#f2f2ef";
    context.fillRect(0, 0, width, height);
    for (let x = 0; x < width; x += 22) {
      context.fillStyle = black ? "rgba(255,255,255,0.05)" : "rgba(150,155,160,0.35)";
      context.fillRect(x, 0, 2, height);
    }
    context.fillStyle = QUICK_GOLD;
    context.fillRect(0, height - 46, width, 14);
    speckle(context, width, height, 1500, [black ? "#2a2c30" : "#9aa0a6"], 2, 83);
  });
  void loadQuickLogo()
    .then((image) => {
      const canvas = texture.image as HTMLCanvasElement;
      const context = canvas.getContext("2d");
      if (!context) return;
      drawQuickLogo(context, image, 60, 40, 150, !black);
      texture.needsUpdate = true;
    })
    .catch(() => undefined);
  return texture;
}

/** Transparent decal with the Quick logo, for cab doors. */
export function quickDecalTexture(livery: QuickLivery): THREE.CanvasTexture {
  const texture = canvasTexture(512, 128, (context, width, height) => {
    context.clearRect(0, 0, width, height);
  });
  void loadQuickLogo()
    .then((image) => {
      const canvas = texture.image as HTMLCanvasElement;
      const context = canvas.getContext("2d");
      if (!context) return;
      drawQuickLogo(context, image, 0, 4, 120, livery === "white");
      texture.needsUpdate = true;
    })
    .catch(() => undefined);
  return texture;
}

/** Quick corporate colors, shared by every branded sign in the map. */
export const QUICK_YELLOW = "#FDD402";
export const QUICK_BLACK = "#0A0A0A";

/**
 * Black board with a yellow rim, the Quick logo on the left and the text on the right.
 * `kicker` is the small yellow line above the main text (e.g. "PASILLO").
 */
export function brandedSignTexture(options: {
  text: string;
  kicker?: string;
  width?: number;
  height?: number;
}): THREE.CanvasTexture {
  const width = options.width ?? 768;
  const height = options.height ?? 200;
  const rim = Math.round(height * 0.05);
  const logoHeight = height * 0.36;
  const logoWidth = logoHeight * ((1090 * QUICK_WORD_FRACTION) / 275);
  const divider = rim * 3 + logoWidth + rim * 1.5;
  const paint = (context: CanvasRenderingContext2D) => {
    context.fillStyle = QUICK_BLACK;
    context.fillRect(0, 0, width, height);
    context.strokeStyle = QUICK_YELLOW;
    context.lineWidth = rim;
    context.strokeRect(rim / 2, rim / 2, width - rim, height - rim);
    context.fillStyle = QUICK_YELLOW;
    context.fillRect(divider, height * 0.2, Math.max(3, rim * 0.5), height * 0.6);
    const left = divider + rim * 2;
    const room = width - left - rim * 2;
    context.textAlign = "left";
    context.textBaseline = "middle";
    if (options.kicker) {
      context.fillStyle = QUICK_YELLOW;
      context.font = `700 ${Math.round(height * 0.2)}px sans-serif`;
      context.fillText(options.kicker, left, height * 0.32, room);
      context.fillStyle = "#ffffff";
      context.font = `800 ${Math.round(height * 0.4)}px sans-serif`;
      context.fillText(options.text, left, height * 0.64, room);
    } else {
      context.fillStyle = "#ffffff";
      context.font = `800 ${Math.round(height * 0.42)}px sans-serif`;
      context.fillText(options.text, left, height * 0.53, room);
    }
  };
  const texture = canvasTexture(width, height, (context) => paint(context));
  void loadQuickLogo()
    .then((image) => {
      const canvas = texture.image as HTMLCanvasElement;
      const context = canvas.getContext("2d");
      if (!context) return;
      drawQuickLogo(context, image, rim * 3, (height - logoHeight) / 2, logoHeight, false);
      texture.needsUpdate = true;
    })
    .catch(() => undefined);
  return texture;
}

/** Text on a solid board, used for dock numbers, aisle letters and area signs. */
export function signTexture(
  text: string,
  options: {
    width?: number;
    height?: number;
    background?: string;
    color?: string;
    border?: string;
    font?: string;
  } = {},
): THREE.CanvasTexture {
  const width = options.width ?? 256;
  const height = options.height ?? 128;
  return canvasTexture(width, height, (context) => {
    context.fillStyle = options.background ?? "#f7f5f0";
    context.fillRect(0, 0, width, height);
    if (options.border) {
      context.strokeStyle = options.border;
      context.lineWidth = Math.max(4, height * 0.06);
      context.strokeRect(context.lineWidth / 2, context.lineWidth / 2, width - context.lineWidth, height - context.lineWidth);
    }
    context.fillStyle = options.color ?? "#1c1b19";
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.font = options.font ?? `700 ${Math.round(height * 0.62)}px sans-serif`;
    context.fillText(text, width / 2, height / 2 + height * 0.03);
  });
}

/** Floating callout over the selected location (dark chip, cyan rim). */
export function calloutTexture(text: string): THREE.CanvasTexture {
  return canvasTexture(512, 160, (context, width, height) => {
    context.clearRect(0, 0, width, height);
    const radius = 26;
    context.beginPath();
    context.moveTo(radius + 6, 6);
    context.arcTo(width - 6, 6, width - 6, height - 6, radius);
    context.arcTo(width - 6, height - 6, 6, height - 6, radius);
    context.arcTo(6, height - 6, 6, 6, radius);
    context.arcTo(6, 6, width - 6, 6, radius);
    context.closePath();
    context.fillStyle = "rgba(10,18,28,0.92)";
    context.fill();
    context.lineWidth = 6;
    context.strokeStyle = "#FDD402";
    context.stroke();
    context.fillStyle = "#ffffff";
    context.font = "700 78px sans-serif";
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillText(text, width / 2, height / 2 + 4);
  });
}

function drawWalker(context: CanvasRenderingContext2D, x: number, y: number, size: number): void {
  context.save();
  context.translate(x, y);
  context.fillStyle = "#ffffff";
  context.strokeStyle = "#ffffff";
  context.lineCap = "round";
  context.lineWidth = size * 0.17;
  context.beginPath();
  context.arc(0, -size * 0.42, size * 0.14, 0, Math.PI * 2);
  context.fill();
  context.beginPath();
  context.moveTo(0, -size * 0.22);
  context.lineTo(0, size * 0.1);
  context.moveTo(0, size * 0.1);
  context.lineTo(-size * 0.2, size * 0.48);
  context.moveTo(0, size * 0.1);
  context.lineTo(size * 0.22, size * 0.48);
  context.moveTo(-size * 0.24, -size * 0.04);
  context.lineTo(0, -size * 0.18);
  context.lineTo(size * 0.24, -size * 0.04);
  context.stroke();
  context.restore();
}

/** Green pedestrian lane along a wall. One tile repeats every 8 m of lane. */
export function walkwayTexture(repeat: number): THREE.CanvasTexture {
  return canvasTexture(
    96,
    512,
    (context, width, height) => {
      context.fillStyle = "#2FA35B";
      context.fillRect(0, 0, width, height);
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, 5, height);
      context.fillRect(width - 5, 0, 5, height);
      drawWalker(context, width / 2, height / 2, 58);
    },
    { repeat: [1, repeat] },
  );
}

/**
 * Floor marks between the dock wall and the first rack, as painted in a real warehouse:
 * dock safety hatch, staging zone, forklift lane, walkway, crossings and aisle-start line.
 * Canvas y=0 is the dock wall (z=0) and grows into the building.
 */
export function stagingFloorTexture(
  widthMeters: number,
  depthMeters: number,
  docks: readonly number[],
  doorWidth: number,
  marks: {
    stagingStart: number;
    stagingEnd: number;
    laneStart: number;
    laneEnd: number;
    walkStart: number;
    walkEnd: number;
    aisleLine: number;
  },
): THREE.CanvasTexture {
  const pxPerMeter = Math.min(48, 8192 / widthMeters);
  const width = Math.round(widthMeters * pxPerMeter);
  const height = Math.round(depthMeters * pxPerMeter);
  const m = (value: number) => value * pxPerMeter;
  const YELLOW = "#F2C200";
  const edge = 2.2;
  const usable = widthMeters - edge * 2;
  return canvasTexture(
    width,
    height,
    (context) => {
      context.clearRect(0, 0, width, height);

      // Staging zone: tinted area with a solid border, split into receiving and shipping.
      context.fillStyle = "rgba(253,212,2,0.2)";
      context.fillRect(m(edge), m(marks.stagingStart), m(usable), m(marks.stagingEnd - marks.stagingStart));
      context.strokeStyle = YELLOW;
      context.lineWidth = Math.max(3, m(0.16));
      context.strokeRect(m(edge), m(marks.stagingStart), m(usable), m(marks.stagingEnd - marks.stagingStart));
      context.fillStyle = "#1C1B19";
      for (let z = marks.stagingStart + 0.2; z < marks.stagingEnd - 0.3; z += 1) {
        context.fillRect(m(widthMeters / 2) - 1, m(z), Math.max(2, m(0.1)), m(0.55));
      }

      // Pallet positions and the safety hatch right behind each door.
      context.strokeStyle = YELLOW;
      context.lineWidth = Math.max(2, m(0.09));
      for (const x of docks) {
        for (const row of [0, 1]) {
          context.strokeRect(m(x - doorWidth / 2 + 0.2), m(3.05 + row * 2.6), m(doorWidth - 0.4), m(2.1));
        }
        const left = x - doorWidth / 2;
        for (let stripe = 0; stripe < 8; stripe += 1) {
          context.fillStyle = stripe % 2 === 0 ? YELLOW : "#1C1B19";
          context.fillRect(m(left + (stripe * doorWidth) / 8), m(2.2), m(doorWidth / 8) + 1, m(0.55));
        }
      }

      // Forklift lane: two-way, with center dashes and direction arrows.
      context.fillStyle = "rgba(150,155,160,0.55)";
      context.fillRect(0, m(marks.laneStart), width, m(marks.laneEnd - marks.laneStart));
      context.fillStyle = YELLOW;
      context.fillRect(0, m(marks.laneStart), width, Math.max(3, m(0.12)));
      context.fillRect(0, m(marks.laneEnd) - Math.max(3, m(0.12)), width, Math.max(3, m(0.12)));
      const center = (marks.laneStart + marks.laneEnd) / 2;
      context.fillStyle = "#ffffff";
      for (let x = 0; x < widthMeters; x += 2.4) context.fillRect(m(x), m(center) - 1, m(1.3), Math.max(2, m(0.09)));
      const arrow = (x: number, z: number, direction: number) => {
        context.beginPath();
        context.moveTo(m(x - 0.35 * direction), m(z - 0.38));
        context.lineTo(m(x + 0.1 * direction), m(z - 0.38));
        context.lineTo(m(x + 0.5 * direction), m(z));
        context.lineTo(m(x + 0.1 * direction), m(z + 0.38));
        context.lineTo(m(x - 0.35 * direction), m(z + 0.38));
        context.lineTo(m(x + 0.05 * direction), m(z));
        context.closePath();
        context.fill();
      };
      for (let x = 6; x < widthMeters - 3; x += 12) {
        arrow(x, marks.laneStart + 0.72, 1);
        arrow(x + 6, marks.laneEnd - 0.72, -1);
      }

      // Pedestrian walkway across the aisle heads.
      context.fillStyle = "#2FA35B";
      context.fillRect(0, m(marks.walkStart), width, m(marks.walkEnd - marks.walkStart));
      context.fillStyle = "#ffffff";
      context.fillRect(0, m(marks.walkStart), width, Math.max(2, m(0.07)));
      context.fillRect(0, m(marks.walkEnd) - Math.max(2, m(0.07)), width, Math.max(2, m(0.07)));
      const walkMid = (marks.walkStart + marks.walkEnd) / 2;
      for (let x = 4; x < widthMeters - 1; x += 7) drawWalker(context, m(x), m(walkMid), m(1.1));

      // Zebra crossings from staging over the lane to the walkway.
      const crossings: number[] = [];
      for (let index = 1; index < docks.length; index += 3) {
        const a = docks[index - 1];
        const b = docks[index];
        if (a !== undefined && b !== undefined) crossings.push((a + b) / 2);
      }
      if (crossings.length === 0) crossings.push(widthMeters / 2);
      for (const x of crossings) {
        context.fillStyle = "#2FA35B";
        context.fillRect(m(x - 1.2), m(marks.laneStart), m(2.4), m(marks.laneEnd - marks.laneStart));
        context.fillStyle = "#ffffff";
        for (let z = marks.laneStart + 0.12; z < marks.laneEnd - 0.2; z += 0.56) {
          context.fillRect(m(x - 1.2), m(z), m(2.4), m(0.28));
        }
      }

      // Line where the aisles begin.
      for (let x = 0; x < widthMeters; x += 1) {
        context.fillStyle = Math.floor(x) % 2 === 0 ? YELLOW : "#1C1B19";
        context.fillRect(m(x), m(marks.aisleLine), m(1) + 1, m(0.2));
      }

      // Stencils, once for each reading direction: from the docks and from the aisles.
      context.fillStyle = "rgba(122,100,0,0.9)";
      context.font = `800 ${Math.round(m(0.62))}px sans-serif`;
      context.textAlign = "center";
      context.textBaseline = "middle";
      for (const [text, x] of [
        ["RECEPCIÓN · STAGING", widthMeters * 0.25],
        ["DESPACHO · STAGING", widthMeters * 0.75],
      ] as const) {
        context.fillText(text, m(x), m(8.45));
        context.save();
        context.translate(m(x), m(9.55));
        context.rotate(Math.PI);
        context.fillText(text, 0, 0);
        context.restore();
      }
    },
    { anisotropy: 16 },
  );
}
