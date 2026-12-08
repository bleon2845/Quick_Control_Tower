"use client";

import { useEffect, useRef, useState } from "react";
import {
  DELAYED_LOADING_DELAY_MS,
  DELAYED_LOADING_MIN_VISIBLE_MS,
  INITIAL_DELAYED_LOADING,
  delayedLoadingWait,
  reduceDelayedLoading,
} from "@/shared/hooks/delayed-loading";

type DelayedLoadingOptions = {
  delayMs?: number;
  minVisibleMs?: number;
};

export function useDelayedLoading(isLoading: boolean, options?: DelayedLoadingOptions): boolean {
  const delayMs = options?.delayMs ?? DELAYED_LOADING_DELAY_MS;
  const minVisibleMs = options?.minVisibleMs ?? DELAYED_LOADING_MIN_VISIBLE_MS;
  const phaseRef = useRef(INITIAL_DELAYED_LOADING);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    let timer: number | undefined;

    const tick = () => {
      const now = Date.now();
      const next = reduceDelayedLoading(phaseRef.current, isLoading, now, delayMs, minVisibleMs);
      phaseRef.current = next;
      setVisible(next.visible);
      const wait = delayedLoadingWait(next, isLoading, now, delayMs, minVisibleMs);
      if (wait != null) timer = window.setTimeout(tick, wait);
    };

    tick();
    return () => {
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [isLoading, delayMs, minVisibleMs]);

  return visible;
}
