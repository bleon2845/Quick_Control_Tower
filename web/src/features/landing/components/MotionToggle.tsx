"use client";

import { Pause, Play } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { useLandingMotion } from "@/features/landing/hooks/useDotScenes";

type MotionToggleProps = {
  light?: boolean;
  className?: string;
};

export function MotionToggle({ light = false, className = "" }: MotionToggleProps) {
  const { t } = useTranslation();
  const { paused, togglePause, reduceMotion } = useLandingMotion();
  if (reduceMotion) return null;
  const label = t(paused ? "landing.chrome.play" : "landing.chrome.pause");
  const Icon = paused ? Play : Pause;

  return (
    <button
      type="button"
      onClick={togglePause}
      title={label}
      aria-label={label}
      className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full border focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 max-[1023px]:h-11 max-[1023px]:w-11 ${
        light
          ? "landing-focus-on-light border-cabina-b1 bg-cabina-s1 text-cabina-t1 focus-visible:outline-cabina-t1"
          : "border-grafito-line bg-grafito-ink text-grafito-d1 focus-visible:outline-cabina-y"
      } ${className}`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden />
    </button>
  );
}
