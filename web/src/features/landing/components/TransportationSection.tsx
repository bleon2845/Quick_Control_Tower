"use client";

import { Layers, Package, Route, Truck, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { MAP_HUB, MAP_VIEW, mapLayout, routePath, SERVICE_MAPS, type ServiceIcon } from "@/features/landing/model/service-maps";

const ICONS: Record<ServiceIcon, LucideIcon> = {
  package: Package,
  truck: Truck,
  route: Route,
  layers: Layers,
};

export function TransportationSection() {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const [reduce, setReduce] = useState(false);
  const [live, setLive] = useState(false);
  const rootRef = useRef<HTMLElement>(null);
  const tickRef = useRef<HTMLElement>(null);
  const indexRef = useRef(0);
  const pinnedRef = useRef(false);
  const service = SERVICE_MAPS[index];
  const layout = mapLayout(service.frame);
  const hub = layout.project(MAP_HUB.lon, MAP_HUB.lat);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReduce(media.matches);
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false;
    let started = performance.now();
    let frame = 0;
    const stop = () => {
      window.cancelAnimationFrame(frame);
      frame = 0;
    };
    const loop = (now: number) => {
      if (document.hidden || pinnedRef.current || !visible || media.matches) {
        frame = 0;
        return;
      }
      frame = window.requestAnimationFrame(loop);
      const progress = (now - started) / 7000;
      if (tickRef.current) tickRef.current.style.width = `${Math.min(100, progress * 100)}%`;
      if (progress >= 1) {
        const next = (indexRef.current + 1) % SERVICE_MAPS.length;
        indexRef.current = next;
        setIndex(next);
        started = now;
      }
    };
    const start = () => {
      if (frame || media.matches || document.hidden || !visible) return;
      started = performance.now();
      frame = window.requestAnimationFrame(loop);
    };
    const observer = new IntersectionObserver(([entry]) => {
      const next = entry.isIntersecting;
      if (next && !visible) started = performance.now();
      visible = next;
      setLive(next);
      if (next) start();
      else stop();
    }, { threshold: 0.4 });
    observer.observe(root);
    const onVisibility = () => {
      if (document.hidden) stop();
      else start();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      stop();
      observer.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  const select = (next: number) => {
    pinnedRef.current = true;
    indexRef.current = next;
    setIndex(next);
  };

  return (
    <section ref={rootRef} id="red" data-page-section data-landing-scene="map" className="flex min-h-[100svh] flex-col justify-center px-6 py-24 min-[961px]:px-8">
      <div className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-12 min-[1101px]:grid-cols-[1fr_1.35fr]">
        <div className="min-w-0">
          <div data-dot-anchor data-word={t("landing.stage.words.transportation")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
          <h2 className="mt-1.5 text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.transport.title")}</h2>
          <p className="mt-3 text-[16.5px] text-grafito-d2">{t("landing.stage.transport.lead")}</p>
          <div role="tablist" className="mt-6 flex flex-col gap-1.5">
            {SERVICE_MAPS.map((item, itemIndex) => {
              const Icon = ICONS[item.icon];
              const selected = itemIndex === index;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => select(itemIndex)}
                  className={`relative grid grid-cols-[44px_1fr] gap-3.5 rounded-[14px] border px-4 pb-4 pt-3.5 text-left ${
                    selected ? "border-grafito-line bg-grafito-ink2" : "border-transparent hover:bg-grafito-ink2"
                  }`}
                >
                  <span className={`grid h-11 w-11 place-items-center rounded-xl ${selected ? "bg-cabina-y text-grafito-ink" : "bg-grafito-ink3 text-grafito-d2"}`}>
                    <Icon className="h-5 w-5" aria-hidden />
                  </span>
                  <span>
                    <b className="block text-[17px] font-semibold">{t(item.nameKey)}</b>
                    <span className="mt-0.5 block text-sm leading-snug text-grafito-d2">{t(item.textKey)}</span>
                  </span>
                  <span className={`absolute bottom-[7px] left-[74px] right-4 h-0.5 overflow-hidden rounded-sm bg-grafito-ink3 ${selected ? "opacity-100" : "opacity-0"}`}>
                    <i ref={selected ? tickRef : undefined} className="block h-full w-0 bg-cabina-y" />
                  </span>
                </button>
              );
            })}
          </div>
          <a href="#equipo" className="mt-3.5 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <img src="/images/landing/team/santiago.png" alt="" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t("landing.stage.transport.owner.name")}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t("landing.stage.transport.owner.role")}</span>
            </span>
          </a>
        </div>
        <div className="min-w-0 rounded-2xl border border-grafito-line bg-grafito-ink2/35 px-[18px] pb-2 pt-[18px]">
          <div className="flex items-center justify-between px-1 pb-2">
            <b className="font-semibold">{t(service.nameKey)}</b>
            <span className="text-[13.5px] text-grafito-d2">{t(service.scopeKey)}</span>
          </div>
          <svg
            data-map-anchor
            data-map-frame={service.frame}
            viewBox={`0 0 ${MAP_VIEW.width} ${MAP_VIEW.height}`}
            role="img"
            aria-label={t(service.nameKey)}
            className="block h-auto w-full"
          >
            {service.cities.map((city, cityIndex) => {
              const point = layout.project(city.lon, city.lat);
              const inbound = service.inboundEven && cityIndex % 2 === 0;
              const path = routePath(inbound ? point : hub, inbound ? hub : point, cityIndex);
              const right = point.x >= hub.x;
              const duration = 5 + cityIndex * 0.7;
              return (
                <g key={city.nameKey}>
                  <path d={path} fill="none" stroke="#EDEEF0" strokeOpacity="0.5" strokeWidth="1.6" strokeDasharray="3 5" />
                  {live && !reduce ? [0, 1].map((copy) => (
                    <circle key={copy} r="5" fill="#FDD402" stroke="#0E1013" strokeWidth="1.5">
                      <animateMotion dur={`${duration}s`} begin={`${-copy * (duration / 2)}s`} repeatCount="indefinite" path={path} />
                    </circle>
                  )) : null}
                  <circle cx={point.x} cy={point.y} r="5" fill="#0E1013" stroke="#EDEEF0" strokeWidth="2" />
                  <text x={point.x + (right ? 10 : -10)} y={point.y + 5} textAnchor={right ? "start" : "end"} fontSize="14" fontWeight="600" fill="#EDEEF0">
                    {t(city.nameKey)}
                  </text>
                </g>
              );
            })}
            {live && !reduce ? (
              <circle cx={hub.x} cy={hub.y} r="10" fill="#FDD402" opacity="0.35">
                <animate attributeName="r" values="10;26;10" dur="2.4s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0.45;0;0.45" dur="2.4s" repeatCount="indefinite" />
              </circle>
            ) : null}
            <circle cx={hub.x} cy={hub.y} r="9" fill="#FDD402" stroke="#0E1013" strokeWidth="2" />
            <text x={hub.x - 16} y={hub.y - 12} textAnchor="end" fontSize="15" fontWeight="700" fill="#FDD402">
              {t(MAP_HUB.labelKey)}
            </text>
          </svg>
        </div>
      </div>
    </section>
  );
}
