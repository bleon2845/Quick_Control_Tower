"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { useLandingMotion } from "@/features/landing/hooks/useDotScenes";

const STOPS = [
  { id: "inicio", labelKey: "landing.stage.rail.home" },
  { id: "ecosistema", labelKey: "landing.stage.rail.ecosystem" },
  { id: "red", labelKey: "landing.stage.rail.transportation" },
  { id: "m-wh", labelKey: "landing.stage.rail.warehouse" },
  { id: "benef", labelKey: "landing.stage.rail.benefits" },
  { id: "plataforma", labelKey: "landing.stage.rail.platform" },
  { id: "agentes", labelKey: "landing.stage.rail.agents" },
  { id: "integ", labelKey: "landing.stage.rail.integrations" },
  { id: "equipo", labelKey: "landing.stage.rail.team" },
  { id: "preguntas", labelKey: "landing.stage.rail.faq" },
] as const;

const PLATFORM_IDS = new Set(["plataforma", "m-kpi", "m-fin", "m-com"]);

export function SectionRail() {
  const { t } = useTranslation();
  const { activeId } = useLandingMotion();

  return (
    <nav className="landing-rail pointer-events-none fixed right-[22px] top-1/2 z-40 hidden -translate-y-1/2 flex-col gap-1.5 min-[1241px]:flex" aria-label={t("landing.stage.rail.label")}>
      {STOPS.map((stop) => {
        const active = stop.id === "plataforma" ? PLATFORM_IDS.has(activeId) : activeId === stop.id;
        return (
          <a
            key={stop.id}
            href={`#${stop.id}`}
            aria-current={active ? "location" : undefined}
            className={`group pointer-events-auto relative flex h-6 min-w-6 items-center justify-end text-[12.5px] font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cabina-y ${active ? "text-grafito-d1" : "text-grafito-d3"}`}
          >
            <span className="pointer-events-none absolute right-full mr-2.5 translate-x-1.5 whitespace-nowrap opacity-0 transition group-hover:translate-x-0 group-hover:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:opacity-100 motion-reduce:transition-none">
              {t(stop.labelKey)}
            </span>
            <i aria-hidden className={`h-0.5 rounded-sm ${active ? "w-[26px] bg-cabina-y" : "w-3.5 bg-grafito-line2"}`} />
          </a>
        );
      })}
    </nav>
  );
}
