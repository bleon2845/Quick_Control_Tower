"use client";

import { useEffect, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";

const STEPS = ["neighborhood", "docks", "receiving", "aisle"] as const;

type Warehouse3DTourProps = {
  playing: boolean;
};

export function Warehouse3DTour({ playing }: Warehouse3DTourProps) {
  const { t } = useTranslation();
  const [step, setStep] = useState(0);
  const [pinned, setPinned] = useState(false);

  useEffect(() => {
    if (!playing || pinned) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(() => {
      setStep((current) => (current + 1) % STEPS.length);
    }, 3800);
    return () => window.clearInterval(timer);
  }, [playing, pinned]);

  return (
    <div className="absolute inset-0 bg-cabina-s3">
      {STEPS.map((key, index) => (
        <img
          key={`${key}-${step === index ? "on" : "off"}`}
          src={`/images/landing/wh3d_${index + 1}.jpg`}
          alt={t(`landing.stage.modules.tour.steps.${key}`)}
          className={`absolute inset-0 h-full w-full object-cover ${step === index ? "landing-tour-pan opacity-100" : "opacity-0"}`}
        />
      ))}
      <span className="absolute left-3 top-3 inline-flex h-[30px] items-center gap-2 rounded-lg bg-grafito-ink/80 px-2.5 text-[12.5px] font-semibold text-grafito-d1">
        <span className="h-1.5 w-1.5 rounded-full bg-cabina-y" aria-hidden />
        {t("landing.stage.modules.tour.live")}
      </span>
      <div className="absolute bottom-3 left-3 right-3 flex flex-wrap gap-1.5">
        {STEPS.map((key, index) => {
          const selected = step === index;
          return (
            <button
              key={key}
              type="button"
              aria-pressed={selected}
              onClick={() => {
                setPinned(true);
                setStep(index);
              }}
              className={`inline-flex h-[30px] items-center gap-1.5 rounded-lg px-2.5 text-[12.5px] font-semibold ${
                selected ? "bg-cabina-y text-grafito-ink" : "bg-grafito-ink/80 text-grafito-d2"
              }`}
            >
              <i className={`grid h-[18px] w-[18px] place-items-center rounded-full text-[11px] not-italic ${selected ? "bg-grafito-ink text-cabina-y" : "bg-grafito-ink3"}`}>
                {index + 1}
              </i>
              <span className={selected ? "" : "max-[560px]:hidden"}>{t(`landing.stage.modules.tour.steps.${key}`)}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
