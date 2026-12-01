"use client";

import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { DotFlow } from "@/features/landing/components/DotFlow";
import { QuoteFab } from "@/features/landing/components/QuoteFab";
import { SectionRail } from "@/features/landing/components/SectionRail";
import { LandingMotionContext } from "@/features/landing/hooks/useDotScenes";

type LandingFrameProps = {
  children: ReactNode;
};

export function LandingFrame({ children }: LandingFrameProps) {
  const [activeId, setActiveId] = useState("inicio");
  const [paused, setPaused] = useState(false);
  const [reduceMotion, setReduceMotion] = useState(false);
  const togglePause = useCallback(() => setPaused((value) => !value), []);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReduceMotion(media.matches);
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  const motion = useMemo(
    () => ({ activeId, paused, togglePause, reduceMotion }),
    [activeId, paused, reduceMotion, togglePause],
  );

  return (
    <LandingMotionContext.Provider value={motion}>
      <DotFlow onScene={setActiveId} />
      <SectionRail />
      <QuoteFab />
      <div className="relative z-[1]">{children}</div>
    </LandingMotionContext.Provider>
  );
}
