"use client";

import { createContext, useContext, useEffect, useRef, type RefObject } from "react";
import { DotEngine } from "@/features/landing/model/dot-engine";
import type { LiveScene } from "@/features/landing/model/dot-shapes";

type LandingMotionValue = {
  activeId: string;
  paused: boolean;
  togglePause: () => void;
  reduceMotion: boolean;
};

export const LandingMotionContext = createContext<LandingMotionValue>({
  activeId: "inicio",
  paused: false,
  togglePause: () => undefined,
  reduceMotion: false,
});

export function useLandingMotion() {
  return useContext(LandingMotionContext);
}

function readScenes(): LiveScene[] {
  return [...document.querySelectorAll<HTMLElement>("[data-landing-scene]")].flatMap((trigger) => {
    if (trigger.getClientRects().length === 0) return [];
    const raw = trigger.dataset.landingScene;
    const kind = raw === "hero" ? "hero" : raw === "map" ? "map" : "word";
    const anchor = kind === "hero" ? trigger : trigger.querySelector<HTMLElement>("[data-dot-anchor]");
    if (!anchor || !trigger.id) return [];
    const mapAnchor = kind === "map" ? trigger.querySelector<HTMLElement>("[data-map-anchor]") : null;
    return [{
      id: trigger.id,
      kind,
      trigger,
      anchor,
      word: anchor.dataset.word ?? "",
      mapFrame: mapAnchor?.dataset.mapFrame ?? "",
      mapAnchor,
    }];
  });
}

function fontFamily() {
  const probe = document.createElement("span");
  probe.className = "font-plex";
  probe.style.position = "absolute";
  probe.style.opacity = "0";
  document.body.appendChild(probe);
  const family = getComputedStyle(probe).fontFamily || "IBM Plex Sans, sans-serif";
  probe.remove();
  return family;
}

type SceneHandlers = {
  onScene: (id: string) => void;
};

export function useDotScenes(canvasRef: RefObject<HTMLCanvasElement | null>, handlers: SceneHandlers) {
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  const { paused, reduceMotion } = useLandingMotion();
  const engineRef = useRef<DotEngine | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const engine = new DotEngine(canvas, reduce);
    engineRef.current = engine;
    engine.setFontFamily(fontFamily());
    let current: LiveScene | null = null;
    let released = false;
    let queued = false;

    const apply = (scene: LiveScene, first: boolean) => {
      current = scene;
      released = false;
      engine.assign(scene, first);
      handlersRef.current.onScene(scene.id);
    };

    const pick = () => {
      const scenes = readScenes();
      if (scenes.length === 0) return;
      const held = [...scenes].reverse().find((scene) => scene.trigger.hasAttribute("data-scene-hold"));
      let next = held ?? scenes[0];
      if (!held) {
        for (const scene of scenes) {
          if (scene.trigger.getBoundingClientRect().top < window.innerHeight * 0.5) next = scene;
        }
      }
      if (!current || next.id !== current.id || next.word !== current.word || next.mapFrame !== current.mapFrame) {
        apply(next, current === null);
      }
      const gone = next.kind === "word" && next.anchor.getBoundingClientRect().bottom < 40;
      if (gone && !released) {
        released = true;
        engine.release();
      } else if (!gone && released) {
        released = false;
        engine.assign(next, false);
      }
    };

    const onScroll = () => {
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(() => {
        queued = false;
        pick();
        engine.follow();
      });
    };
    const onPointer = (event: PointerEvent) => engine.setPointer(event.clientX, event.clientY);
    const onLeave = () => engine.setPointer(-10_000, -10_000);
    const onResize = () => engine.resize();

    const boot = () => {
      const scenes = readScenes();
      if (scenes.length === 0) return;
      engine.start(scenes[0]);
      handlersRef.current.onScene(scenes[0].id);
      current = scenes[0];
      pick();
    };

    let cancelled = false;
    const fontsReady = document.fonts?.ready ?? Promise.resolve();
    void fontsReady.then(() => {
      if (!cancelled) boot();
    });
    const words = new MutationObserver(() => pick());
    words.observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["data-word", "data-map-frame", "data-scene-hold"],
    });
    const onVisibility = () => engine.setHidden(document.hidden);
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("pointermove", onPointer);
    document.addEventListener("pointerleave", onLeave);
    window.addEventListener("resize", onResize);
    document.addEventListener("visibilitychange", onVisibility);
    if (document.hidden) engine.setHidden(true);

    return () => {
      cancelled = true;
      words.disconnect();
      engineRef.current = null;
      engine.destroy();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("pointerleave", onLeave);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [canvasRef]);

  useEffect(() => {
    engineRef.current?.setUserPaused(paused);
  }, [paused]);

  useEffect(() => {
    engineRef.current?.setReduceMotion(reduceMotion);
  }, [reduceMotion]);
}
