import { LOGO_DOTS, LOGO_HEIGHT, LOGO_WIDTH, type LogoTone } from "@/features/landing/model/logo-dots";

export type SceneKind = "hero" | "word" | "map";

export type DotTarget = {
  x: number;
  y: number;
  tone?: LogoTone;
  alpha?: number;
  radius?: number;
};

export type DotShape = {
  points: DotTarget[];
  radius: number;
};

export type LiveScene = {
  id: string;
  kind: SceneKind;
  trigger: HTMLElement;
  anchor: HTMLElement;
  word: string;
  mapFrame: string;
  mapAnchor: HTMLElement | null;
};

/** Places the Quick.us logo inside a box. `cy` is the vertical center as a fraction of the box height. */
export function scaleLogo(width: number, height: number, cy: number, maxWidth: number, maxHeight: number): DotShape {
  const scale = Math.min((width * maxWidth) / LOGO_WIDTH, (height * maxHeight) / LOGO_HEIGHT, 1.05);
  const originX = (width - LOGO_WIDTH * scale) / 2;
  const originY = height * cy - (LOGO_HEIGHT * scale) / 2;
  return {
    points: LOGO_DOTS.map((dot) => ({
      x: originX + dot.x * scale,
      y: originY + dot.y * scale,
      tone: dot.tone,
    })),
    radius: Math.max(1.1, scale * 2.55),
  };
}
