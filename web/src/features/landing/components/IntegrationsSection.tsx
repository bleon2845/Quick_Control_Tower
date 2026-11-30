"use client";

import { useEffect, useState, type ComponentType } from "react";
import { Box, DollarSign, MapPin, Plug, Truck, Users } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";

const NODES: Array<{
  key: string;
  icon: ComponentType<{ className?: string }>;
  x: number;
  y: number;
  place: string;
}> = [
  { key: "quickapp", icon: MapPin, x: 16, y: 22, place: "left-[16%] top-[22%]" },
  { key: "primus", icon: Truck, x: 16, y: 50, place: "left-[16%] top-1/2" },
  { key: "mintsoft", icon: Box, x: 16, y: 78, place: "left-[16%] top-[78%]" },
  { key: "quickbooks", icon: DollarSign, x: 84, y: 22, place: "left-[84%] top-[22%]" },
  { key: "bigin", icon: Users, x: 84, y: 50, place: "left-[84%] top-1/2" },
  { key: "apis", icon: Plug, x: 84, y: 78, place: "left-[84%] top-[78%]" },
];

function curve(x: number, y: number) {
  return `M${x} ${y} C${(x + 360) / 2} ${y} ${(x + 360) / 2} 260 360 260`;
}

export function IntegrationsSection() {
  const { t } = useTranslation();
  const [animate, setAnimate] = useState(false);

  useEffect(() => {
    setAnimate(!window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);

  return (
    <section id="integ" data-page-section data-landing-scene="word" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-12 min-[1101px]:grid-cols-[400px_1fr]">
        <div className="min-w-0">
          <div data-dot-anchor data-word={t("landing.stage.words.integrations")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
          <h2 className="mt-1.5 text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.integrations.title")}</h2>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.integrations.lead")}</p>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.integrations.detail")}</p>
        </div>
        <div className="relative mx-auto aspect-[720/520] w-full max-w-[720px] max-[560px]:aspect-auto">
          <svg viewBox="0 0 720 520" className="absolute inset-0 h-full w-full max-[560px]:hidden" aria-hidden>
            {NODES.map((node, index) => {
              const x = (node.x / 100) * 720;
              const y = (node.y / 100) * 520;
              const path = curve(x, y);
              return (
                <g key={node.key}>
                  <path id={`hub-${node.key}`} d={path} stroke="#3A3F47" strokeWidth="1.5" fill="none" />
                  {animate ? (
                    <circle r="4" fill="#FDD402">
                      <animateMotion dur={`${2.6 + index * 0.25}s`} repeatCount="indefinite" path={path} />
                    </circle>
                  ) : null}
                </g>
              );
            })}
          </svg>
          <div className="absolute left-1/2 top-1/2 z-[1] grid h-[150px] w-[150px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border border-grafito-line2 bg-[radial-gradient(circle,#1d2026,#0E1013)] text-center shadow-[0_0_0_10px_rgba(253,212,2,0.06),0_0_60px_rgba(253,212,2,0.18)] max-[1100px]:h-[110px] max-[1100px]:w-[110px] max-[560px]:static max-[560px]:mx-auto max-[560px]:translate-x-0 max-[560px]:translate-y-0">
            <span>
              <img src="/images/landing/logo-claro.png" alt="" className="mx-auto h-8 w-auto max-[1100px]:h-6" />
              <span className="mt-1.5 block text-[11.5px] text-grafito-d2">{t("landing.stage.integrations.core")}</span>
            </span>
          </div>
          <div className="max-[560px]:mt-4 max-[560px]:grid max-[560px]:grid-cols-2 max-[560px]:gap-3">
            {NODES.map((node) => {
              const Icon = node.icon;
              return (
                <div
                  key={node.key}
                className={`absolute z-[1] flex w-[190px] -translate-x-1/2 -translate-y-1/2 items-center gap-2.5 rounded-[14px] border border-grafito-line bg-grafito-ink2 px-3.5 py-3 max-[1100px]:w-[160px] max-[560px]:static max-[560px]:w-full max-[560px]:translate-x-0 max-[560px]:translate-y-0 ${node.place}`}
                >
                  <span className="grid h-[34px] w-[34px] shrink-0 place-items-center rounded-[9px] bg-grafito-ink3 text-cabina-y">
                    <Icon className="h-4 w-4" aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <b className="block text-sm font-semibold">{t(`landing.stage.integrations.nodes.${node.key}.name`)}</b>
                    <span className="block text-xs text-grafito-d2">{t(`landing.stage.integrations.nodes.${node.key}.role`)}</span>
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
