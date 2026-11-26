"use client";

import { useRef } from "react";
import { useDotScenes } from "@/features/landing/hooks/useDotScenes";

type DotFlowProps = {
  onScene: (id: string) => void;
  onHeroReady: () => void;
};

export function DotFlow({ onScene, onHeroReady }: DotFlowProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  useDotScenes(canvasRef, { onScene, onHeroReady });

  return <canvas ref={canvasRef} className="qct-dot-canvas pointer-events-none fixed inset-0 z-0 h-full w-full" aria-hidden />;
}
