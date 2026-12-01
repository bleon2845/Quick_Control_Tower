"use client";

import { useEffect, useRef, type RefObject } from "react";

type AutoAdvanceOptions = {
  rootRef: RefObject<HTMLElement | null>;
  count: number;
  interval: number;
  paused: boolean;
  pinnedRef: { current: boolean };
  indexRef: { current: number };
  onAdvance: (next: number) => void;
  tickSelector: (index: number) => string;
};

export function useAutoAdvance({
  rootRef,
  count,
  interval,
  paused,
  pinnedRef,
  indexRef,
  onAdvance,
  tickSelector,
}: AutoAdvanceOptions) {
  const pausedRef = useRef(paused);
  pausedRef.current = paused;
  const onAdvanceRef = useRef(onAdvance);
  onAdvanceRef.current = onAdvance;
  const tickSelectorRef = useRef(tickSelector);
  tickSelectorRef.current = tickSelector;
  const controlsRef = useRef({ start: () => {}, stop: () => {} });

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    let visible = false;
    const coarseMedia = window.matchMedia("(pointer: coarse)");
    let hovered = !coarseMedia.matches && root.matches(":hover");
    let focused = root.contains(document.activeElement);
    let elapsed = 0;
    let runningSince = 0;
    let frame = 0;
    const reduceMedia = window.matchMedia("(prefers-reduced-motion: reduce)");
    let reduce = reduceMedia.matches;

    const blocked = () => document.hidden || pinnedRef.current || !visible || reduce || pausedRef.current || hovered || focused;

    const stop = () => {
      if (!frame) return;
      elapsed += performance.now() - runningSince;
      window.cancelAnimationFrame(frame);
      frame = 0;
    };

    const loop = (now: number) => {
      if (blocked()) {
        stop();
        return;
      }
      frame = window.requestAnimationFrame(loop);
      const progress = (elapsed + (now - runningSince)) / interval;
      const bar = root.querySelector<HTMLElement>(tickSelectorRef.current(indexRef.current));
      if (bar) bar.style.width = `${Math.min(100, progress * 100)}%`;
      if (progress >= 1) {
        const next = (indexRef.current + 1) % count;
        indexRef.current = next;
        elapsed = 0;
        runningSince = now;
        onAdvanceRef.current(next);
      }
    };

    const start = () => {
      if (frame || blocked()) return;
      runningSince = performance.now();
      frame = window.requestAnimationFrame(loop);
    };

    controlsRef.current = { start, stop };

    const onPointerEnter = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      hovered = true;
      stop();
    };
    const onPointerLeave = () => {
      hovered = false;
      start();
    };
    const onFocusIn = () => {
      focused = true;
      stop();
    };
    const onFocusOut = (event: FocusEvent) => {
      const next = event.relatedTarget;
      if (next instanceof Node && root.contains(next)) return;
      focused = false;
      start();
    };

    const observer = new IntersectionObserver(([entry]) => {
      const nextVisible = entry.isIntersecting;
      if (!nextVisible) elapsed = 0;
      visible = nextVisible;
      if (visible) start();
      else stop();
    }, { threshold: 0.35 });

    observer.observe(root);
    root.addEventListener("pointerenter", onPointerEnter);
    root.addEventListener("pointerleave", onPointerLeave);
    root.addEventListener("focusin", onFocusIn);
    root.addEventListener("focusout", onFocusOut);
    const onVisibility = () => {
      if (document.hidden) stop();
      else start();
    };
    const onReduce = () => {
      reduce = reduceMedia.matches;
      if (reduce) stop();
      else start();
    };
    document.addEventListener("visibilitychange", onVisibility);
    reduceMedia.addEventListener("change", onReduce);

    return () => {
      stop();
      controlsRef.current = { start: () => {}, stop: () => {} };
      observer.disconnect();
      root.removeEventListener("pointerenter", onPointerEnter);
      root.removeEventListener("pointerleave", onPointerLeave);
      root.removeEventListener("focusin", onFocusIn);
      root.removeEventListener("focusout", onFocusOut);
      document.removeEventListener("visibilitychange", onVisibility);
      reduceMedia.removeEventListener("change", onReduce);
    };
  }, [count, indexRef, interval, pinnedRef, rootRef]);

  useEffect(() => {
    if (paused) controlsRef.current.stop();
    else controlsRef.current.start();
  }, [paused]);
}
