import { LOGO_DOTS } from "@/features/landing/model/logo-dots";
import { scaleLogo, type DotTarget, type LiveScene } from "@/features/landing/model/dot-shapes";
import { MAP_VIEW, mapLayout, type MapFrameId } from "@/features/landing/model/service-maps";

type Tone = "w" | "y";

type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  base: Tone;
  tone: Tone;
  has: boolean;
  ox: number;
  oy: number;
  spring: number;
  wait: number;
  settled: boolean;
  radius: number;
  alpha: number;
  targetRadius: number;
  targetAlpha: number;
};

const COUNT = LOGO_DOTS.length;

/** Every speed below is written for 60 frames per second. */
const STEP_MS = 1000 / 60;
const FREE_ALPHA = 0.16;
const FREE_RADIUS = 1.1;
const WHITE = "#EDEEF0";
const YELLOW = "#FDD402";

function sampleWord(word: string, width: number, height: number, fontFamily: string, cache: Map<string, { points: DotTarget[]; radius: number }>) {
  const key = `${word}|${width}x${height}|${fontFamily}`;
  const cached = cache.get(key);
  if (cached) return cached;
  const off = document.createElement("canvas");
  const context = off.getContext("2d", { willReadFrequently: true });
  if (!context || width < 2 || height < 2) return { points: [] as DotTarget[], radius: 2 };
  let size = height * 0.86;
  context.font = `600 ${size}px ${fontFamily}`;
  const measured = context.measureText(word).width;
  if (measured > width * 0.98) size *= (width * 0.98) / measured;
  off.width = Math.max(1, Math.ceil(width));
  off.height = Math.max(1, Math.ceil(height));
  context.clearRect(0, 0, off.width, off.height);
  context.fillStyle = "#fff";
  context.textBaseline = "middle";
  context.font = `600 ${size}px ${fontFamily}`;
  context.fillText(word, 0, height / 2);
  const step = Math.max(3, Math.round(size / 17));
  const pixels = context.getImageData(0, 0, off.width, off.height).data;
  const points: DotTarget[] = [];
  for (let y = step / 2; y < height; y += step) {
    for (let x = step / 2; x < width; x += step) {
      const alpha = pixels[(Math.floor(y) * off.width + Math.floor(x)) * 4 + 3];
      if (alpha > 130) points.push({ x, y });
    }
  }
  const shape = { points, radius: step * 0.36 };
  cache.set(key, shape);
  return shape;
}

export class DotEngine {
  private readonly particles: Particle[];
  private readonly order: number[];
  private readonly cache = new Map<string, { points: DotTarget[]; radius: number }>();
  private scene: LiveScene | null = null;
  private released = false;
  private userPaused = false;
  private hidden = false;
  private frame = 0;
  private settledFrame = 0;
  private lastChange = 0;
  private lastTime = 0;
  private readonly onScrollPaint = () => {
    if (this.frame === 0) this.scheduleSettledPaint();
  };
  private readonly onCoarse = () => {
    this.coarse = this.coarseMedia?.matches ?? false;
    if (!this.coarse) this.ensureLoop();
  };
  private width = 0;
  private height = 0;
  private fontFamily = "IBM Plex Sans, sans-serif";
  private readonly mouse = { x: -10_000, y: -10_000 };
  private reduceMotion: boolean;
  private coarse: boolean;
  private readonly coarseMedia: MediaQueryList | null;

  constructor(
    private readonly canvas: HTMLCanvasElement,
    reduceMotion: boolean,
  ) {
    this.reduceMotion = reduceMotion;
    this.coarseMedia = window.matchMedia("(pointer: coarse)");
    this.coarse = this.coarseMedia.matches;
    this.coarseMedia.addEventListener("change", this.onCoarse);
    window.addEventListener("scroll", this.onScrollPaint, { passive: true });
    this.particles = Array.from({ length: COUNT }, () => ({
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      base: Math.random() < 0.07 ? "y" : "w",
      tone: "w" as Tone,
      has: false,
      ox: 0,
      oy: 0,
      spring: 0.04,
      wait: 0,
      settled: false,
      radius: 2,
      alpha: 1,
      targetRadius: 2,
      targetAlpha: 1,
    }));
    this.order = [...this.particles.keys()].sort(() => Math.random() - 0.5);
  }

  setFontFamily(family: string) {
    this.fontFamily = family;
    this.cache.clear();
  }

  setPointer(x: number, y: number) {
    this.mouse.x = x;
    this.mouse.y = y;
  }

  start(scene: LiveScene) {
    this.resize();
    const reach = Math.hypot(this.width, this.height) * 0.6;
    for (const particle of this.particles) {
      const angle = Math.random() * Math.PI * 2;
      const distance = reach * (0.55 + Math.random() * 0.6);
      particle.x = this.width / 2 + Math.cos(angle) * distance;
      particle.y = this.height * 0.3 + Math.sin(angle) * distance;
      particle.radius = 1.5;
    }
    this.assign(scene, true);
  }

  setUserPaused(value: boolean) {
    this.userPaused = value;
    if (value) {
      this.snapToTargets();
      this.stopLoop();
      this.scheduleSettledPaint();
      return;
    }
    this.ensureLoop();
  }

  setReduceMotion(value: boolean) {
    this.reduceMotion = value;
    if (value) {
      this.snapToTargets();
      this.stopLoop();
      this.scheduleSettledPaint();
      return;
    }
    this.ensureLoop();
  }

  setHidden(value: boolean) {
    this.hidden = value;
    if (value) {
      this.stopLoop();
      return;
    }
    if (this.userPaused || this.reduceMotion) this.scheduleSettledPaint();
    else this.ensureLoop();
  }

  follow() {
    if (this.frame === 0) this.scheduleSettledPaint();
  }

  private canAnimate() {
    return !this.reduceMotion && !this.userPaused && !this.hidden;
  }

  private ensureLoop() {
    if (this.frame || !this.canAnimate()) return;
    this.lastTime = 0;
    this.frame = window.requestAnimationFrame(this.tick);
  }

  private stopLoop() {
    window.cancelAnimationFrame(this.frame);
    this.frame = 0;
  }

  private readonly tick = (time: number) => {
    if (!this.canAnimate()) {
      this.stopLoop();
      this.scheduleSettledPaint();
      return;
    }
    this.frame = window.requestAnimationFrame(this.tick);
    this.draw(time);
    const settled = this.everyoneHome();
    const expired = this.lastChange > 0 && time - this.lastChange >= 4000;
    if (this.coarse && (settled || expired)) {
      this.snapToTargets();
      const context = this.canvas.getContext("2d");
      if (context) this.paintSettled(context);
      this.stopLoop();
    }
  };

  private everyoneHome() {
    let held = 0;
    for (const particle of this.particles) {
      if (!particle.has) continue;
      held += 1;
      if (!particle.settled) return false;
    }
    return held > 0;
  }

  assign(scene: LiveScene, first: boolean) {
    // A new map inside the same section forms faster than a new section.
    const sameSection = !first && !this.released && this.scene?.id === scene.id;
    this.released = false;
    this.scene = scene;
    this.lastChange = performance.now();
    const shape = this.build(scene);
    const total = shape.points.length;
    const now = performance.now();
    for (const particle of this.particles) {
      particle.has = false;
      particle.settled = false;
    }
    const used = Math.min(total, COUNT);
    for (let index = 0; index < used; index += 1) {
      const particle = this.particles[this.order[index]];
      const point = shape.points[total > COUNT ? Math.floor((index * total) / COUNT) : index];
      particle.has = true;
      particle.ox = point.x;
      particle.oy = point.y;
      particle.tone = point.tone ?? particle.base;
      particle.targetRadius = point.radius ?? shape.radius;
      particle.targetAlpha = point.alpha ?? 1;
      particle.spring = sameSection ? 0.05 + Math.random() * 0.04 : 0.03 + Math.random() * 0.035;
      particle.wait = now + (first
        ? Math.random() * 900 + (particle.tone === "y" ? 450 : 0)
        : Math.random() * (sameSection ? 140 : 380));
    }
    if (this.reduceMotion || this.userPaused) {
      this.snapToTargets();
      this.scheduleSettledPaint();
      return;
    }
    this.ensureLoop();
  }

  release() {
    this.released = true;
    for (const particle of this.particles) {
      particle.has = false;
      particle.settled = false;
      particle.vx = particle.vx * 0.2 + (Math.random() - 0.5) * 1.2;
      particle.vy = particle.vy * 0.2 + (Math.random() - 0.5) * 1.2;
    }
    if (!this.canAnimate()) {
      this.snapToTargets();
      this.scheduleSettledPaint();
    }
  }

  resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    this.width = window.innerWidth;
    this.height = window.innerHeight;
    this.canvas.width = this.width * ratio;
    this.canvas.height = this.height * ratio;
    const context = this.canvas.getContext("2d");
    context?.setTransform(ratio, 0, 0, ratio, 0, 0);
    this.cache.clear();
    if (this.scene && !this.released) this.assign(this.scene, false);
  }

  refresh() {
    this.cache.clear();
    if (this.scene && !this.released) this.assign(this.scene, false);
  }

  destroy() {
    this.stopLoop();
    window.cancelAnimationFrame(this.settledFrame);
    this.settledFrame = 0;
    this.coarseMedia?.removeEventListener("change", this.onCoarse);
    window.removeEventListener("scroll", this.onScrollPaint);
  }

  private scheduleSettledPaint() {
    if (this.settledFrame) return;
    this.settledFrame = window.requestAnimationFrame(() => {
      this.settledFrame = 0;
      const context = this.canvas.getContext("2d");
      if (context) this.paintSettled(context);
    });
  }

  private paintSettled(context: CanvasRenderingContext2D) {
    context.globalCompositeOperation = "source-over";
    context.clearRect(0, 0, this.width, this.height);
    const anchor = this.scene?.anchor.getBoundingClientRect() ?? { left: 0, top: 0 };
    for (const particle of this.particles) {
      if (particle.has) {
        this.stamp(context, particle.tone, anchor.left + particle.ox, anchor.top + particle.oy, particle.targetRadius, particle.targetAlpha * 0.92);
      } else if (!this.reduceMotion) {
        this.stamp(context, particle.tone, particle.x, particle.y, FREE_RADIUS, FREE_ALPHA);
      }
    }
    context.globalAlpha = 1;
  }

  private stamp(context: CanvasRenderingContext2D, tone: Tone, x: number, y: number, radius: number, alpha: number) {
    context.globalAlpha = tone === "y" && alpha > FREE_ALPHA ? 1 : alpha;
    context.fillStyle = tone === "y" ? YELLOW : WHITE;
    context.beginPath();
    context.arc(x, y, radius, 0, Math.PI * 2);
    context.fill();
  }

  private snapToTargets() {
    if (!this.scene) return;
    const rect = this.scene.anchor.getBoundingClientRect();
    for (const particle of this.particles) {
      if (!particle.has) {
        // Nothing moves here, so a dot that just lost its place can't drift away.
        if (particle.alpha > FREE_ALPHA * 2) {
          particle.x = Math.random() * this.width;
          particle.y = Math.random() * this.height;
        }
        particle.radius = FREE_RADIUS;
        particle.alpha = FREE_ALPHA;
        particle.vx = 0;
        particle.vy = 0;
        continue;
      }
      particle.x = rect.left + particle.ox;
      particle.y = rect.top + particle.oy;
      particle.radius = particle.targetRadius;
      particle.alpha = particle.targetAlpha;
      particle.vx = 0;
      particle.vy = 0;
    }
  }

  private build(scene: LiveScene) {
    const rect = scene.anchor.getBoundingClientRect();
    if (scene.kind === "hero") return scaleLogo(rect.width, window.innerHeight, 0.3, 0.62, 0.26);
    const word = sampleWord(scene.word, rect.width, rect.height, this.fontFamily, this.cache);
    if (scene.kind !== "map" || !scene.mapAnchor) return word;
    if (scene.mapFrame !== "fl" && scene.mapFrame !== "us" && scene.mapFrame !== "na") return word;
    const frame = mapLayout(scene.mapFrame as MapFrameId);
    const mapRect = scene.mapAnchor.getBoundingClientRect();
    if (mapRect.width < 2) return word;
    const scale = mapRect.width / MAP_VIEW.width;
    const originX = mapRect.left - rect.left;
    const originY = mapRect.top - rect.top;
    const radius = Math.max(1.1, frame.radius * scale);
    const land: DotTarget[] = frame.points.map((point) => ({
      x: originX + point.x * scale,
      y: originY + point.y * scale,
      alpha: point.alpha,
      tone: point.tone ?? "w",
      radius,
    }));
    return { points: [...word.points, ...land], radius: word.radius };
  }

  private draw(time: number) {
    const context = this.canvas.getContext("2d");
    if (!context) return;
    const elapsed = this.lastTime ? Math.min((time - this.lastTime) / STEP_MS, 6) : 1;
    this.lastTime = time;
    const steps = Math.max(1, Math.ceil(elapsed / 1.2));
    const step = elapsed / steps;

    // Never clip this canvas: with two areas, clipping drops it to about 5 frames per second.
    context.globalAlpha = 1;
    context.globalCompositeOperation = "destination-out";
    context.fillStyle = `rgba(0,0,0,${1 - 0.7 ** elapsed})`;
    context.fillRect(0, 0, this.width, this.height);
    context.globalCompositeOperation = "source-over";

    const anchor = this.scene?.anchor.getBoundingClientRect() ?? { left: 0, top: 0 };
    for (const particle of this.particles) {
      const previousX = particle.x;
      const previousY = particle.y;
      let wrapped = false;
      for (let index = 0; index < steps; index += 1) {
        wrapped = this.move(particle, anchor.left, anchor.top, time, step) || wrapped;
      }
      if (particle.x < -40 || particle.x > this.width + 40 || particle.y < -40 || particle.y > this.height + 40) continue;
      const speed = Math.hypot(particle.vx, particle.vy);
      if (speed > 2.5 && !wrapped) {
        context.globalAlpha = particle.tone === "y" ? Math.min(0.4, particle.alpha * 2.5) : 0.22 * particle.alpha;
        context.strokeStyle = particle.tone === "y" ? YELLOW : WHITE;
        context.lineWidth = Math.max(1, particle.radius * 0.8);
        context.beginPath();
        context.moveTo(previousX, previousY);
        context.lineTo(particle.x, particle.y);
        context.stroke();
      }
      const twinkle = particle.alpha * (0.8 + 0.2 * Math.sin(time / 900 + particle.oy));
      this.stamp(context, particle.tone, particle.x, particle.y, particle.radius, particle.has ? twinkle : particle.alpha);
    }
    context.globalAlpha = 1;
  }

  /** Moves one dot. Returns true when a free dot leaves one edge and comes back on the other. */
  private move(particle: Particle, left: number, top: number, time: number, step: number) {
    let wrapped = false;
    if (particle.has && time >= particle.wait) {
      const dx = left + particle.ox - particle.x;
      const dy = top + particle.oy - particle.y;
      if (Math.hypot(dx, dy) < 2) particle.settled = true;
      const spring = (particle.settled ? 0.3 : particle.spring) * step;
      const damp = (particle.settled ? 0.55 : 0.82) ** step;
      particle.vx = (particle.vx + dx * spring) * damp;
      particle.vy = (particle.vy + dy * spring) * damp;
      const mouseX = particle.x - this.mouse.x;
      const mouseY = particle.y - this.mouse.y;
      const mouseDistance = mouseX * mouseX + mouseY * mouseY;
      if (!this.coarse && mouseDistance < 8100) {
        const force = (1 - mouseDistance / 8100) * 6 * step;
        const length = Math.sqrt(mouseDistance) || 1;
        particle.vx += (mouseX / length) * force;
        particle.vy += (mouseY / length) * force;
        particle.settled = false;
      }
      const ease = 1 - 0.92 ** step;
      particle.radius += (particle.targetRadius - particle.radius) * ease;
      particle.alpha += (particle.targetAlpha - particle.alpha) * ease;
    } else if (!particle.has) {
      const damp = 0.985 ** step;
      const drift = 0.08 * Math.sqrt(step);
      particle.vx = (particle.vx + (Math.random() - 0.5) * drift) * damp;
      particle.vy = (particle.vy + (Math.random() - 0.5) * drift - 0.004 * step) * damp;
      const ease = 1 - 0.95 ** step;
      particle.radius += (FREE_RADIUS - particle.radius) * ease;
      particle.alpha += (FREE_ALPHA - particle.alpha) * ease;
    } else {
      const damp = 0.96 ** step;
      particle.vx *= damp;
      particle.vy *= damp;
    }
    const speed = Math.hypot(particle.vx, particle.vy);
    if (speed > 70) {
      particle.vx *= 70 / speed;
      particle.vy *= 70 / speed;
    }
    particle.x += particle.vx * step;
    particle.y += particle.vy * step;
    if (!particle.has) {
      const x = particle.x;
      const y = particle.y;
      if (x < -20) particle.x = this.width + 10;
      else if (x > this.width + 20) particle.x = -10;
      if (y < -20) particle.y = this.height + 10;
      else if (y > this.height + 20) particle.y = -10;
      wrapped = particle.x !== x || particle.y !== y;
    }
    return wrapped;
  }
}
