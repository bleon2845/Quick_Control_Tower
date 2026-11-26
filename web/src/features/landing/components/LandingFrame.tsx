"use client";

import { useMemo, useState, type ReactNode } from "react";
import { DotFlow } from "@/features/landing/components/DotFlow";
import { SectionPaging } from "@/features/landing/components/SectionPaging";
import { SectionRail } from "@/features/landing/components/SectionRail";
import { LandingMotionContext } from "@/features/landing/hooks/useDotScenes";

type LandingFrameProps = {
  children: ReactNode;
};

export function LandingFrame({ children }: LandingFrameProps) {
  const [activeId, setActiveId] = useState("inicio");
  const [heroReady, setHeroReady] = useState(false);
  const motion = useMemo(() => ({ activeId, heroReady }), [activeId, heroReady]);

  return (
    <LandingMotionContext.Provider value={motion}>
      <DotFlow onScene={setActiveId} onHeroReady={() => setHeroReady(true)} />
      <SectionPaging />
      <SectionRail />
      <div className="relative z-[1]">{children}</div>
    </LandingMotionContext.Provider>
  );
}
