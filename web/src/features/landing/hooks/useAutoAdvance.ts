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
    let held = false;
    let elapsed = 0;
    let runningSince = 0;
    let frame = 0;
    const reduceMedia = window.matchMedia("(prefers-reduced-motion: reduce)");
    let reduce = reduceMedia.matches;

    const blocked = () => document.hidden || pinnedRef.current || !visible || reduce || pausedRef.current || held;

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

    const onHold = (event: Event) => {
      const entering = event.type === "pointerenter" || event.type === "focusin";
      if (entering) {
        if (!held) stop();
        held = true;
        return;
      }
      const next = event instanceof FocusEvent ? event.relatedTarget : null;
      if (event.type === "focusout" && next instanceof Node && root.contains(next)) return;
      if (event.type === "pointerleave" && root.matches(":hover")) return;
      held = false;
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
    root.addEventListener("pointerenter", onHold);
    root.addEventListener("pointerleave", onHold);
    root.addEventListener("focusin", onHold);
    root.addEventListener("focusout", onHold);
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
      root.removeEventListener("pointerenter", onHold);
      root.removeEventListener("pointerleave", onHold);
      root.removeEventListener("focusin", onHold);
      root.removeEventListener("focusout", onHold);
      document.removeEventListener("visibilitychange", onVisibility);
      reduceMedia.removeEventListener("change", onReduce);
    };
  }, [count, indexRef, interval, pinnedRef, rootRef]);

  useEffect(() => {
    if (paused) controlsRef.current.stop();
    else controlsRef.current.start();
  }, [paused]);
}
