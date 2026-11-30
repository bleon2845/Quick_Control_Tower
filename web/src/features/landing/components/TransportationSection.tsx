"use client";

import { Layers, MapPin, Route, Ship, Truck, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  curvedSegment,
  MAP_HUB,
  MAP_VIEW,
  mapLayout,
  SERVICE_MAPS,
  type HubCity,
  type LabelOffset,
  type LegendSymbol,
  type MapPoint,
  type NamedPoint,
  type ServiceIcon,
  type ServiceMap,
  servicePlaces,
} from "@/features/landing/model/service-maps";

const ICONS: Record<ServiceIcon, LucideIcon> = {
  pin: MapPin,
  truck: Truck,
  layers: Layers,
  ship: Ship,
  route: Route,
};

const LIGHT = "#EDEEF0";
const YELLOW = "#FDD402";
const INK = "#0E1013";

function labelOffset(point: NamedPoint, spanish: boolean): LabelOffset {
  return (spanish ? point.labelEs : undefined) ?? point.label ?? { dx: 8, dy: 4 };
}

function curve(from: MapPoint, to: MapPoint, factor: number) {
  return `M${from.x} ${from.y} ${curvedSegment(from, to, factor)}`;
}

function chain(points: MapPoint[], factor: number) {
  return points.map((point, index) => (index === 0 ? `M${point.x} ${point.y}` : curvedSegment(points[index - 1], point, factor))).join(" ");
}

function hubFactor(city: HubCity, index: number) {
  if (city.northeast) return 0.8;
  return index % 2 === 0 ? -0.8 : 0.8;
}

function LegendMark({ symbol }: { symbol: LegendSymbol }) {
  if (symbol === "yellowDot") {
    return (
      <svg width="14" height="14" aria-hidden>
        <circle cx="7" cy="7" r="4.5" fill={YELLOW} stroke={INK} strokeWidth="1.2" />
      </svg>
    );
  }
  if (symbol === "whiteDot") {
    return (
      <svg width="14" height="14" aria-hidden>
        <circle cx="7" cy="7" r="3.5" fill={LIGHT} />
      </svg>
    );
  }
  if (symbol === "ring") {
    return (
      <svg width="14" height="14" aria-hidden>
        <circle cx="7" cy="7" r="5" fill={INK} stroke={LIGHT} strokeWidth="1.6" />
      </svg>
    );
  }
  if (symbol === "yellowLine") {
    return (
      <svg width="22" height="14" aria-hidden>
        <line x1="1" y1="7" x2="21" y2="7" stroke={YELLOW} strokeWidth="2" />
      </svg>
    );
  }
  if (symbol === "square") {
    return (
      <svg width="14" height="14" aria-hidden>
        <rect x="3" y="3" width="8" height="8" fill={INK} stroke={LIGHT} strokeWidth="1.6" />
      </svg>
    );
  }
  return (
    <svg width="14" height="14" aria-hidden>
      <rect x="3.5" y="3.5" width="7" height="7" transform="rotate(45 7 7)" fill={YELLOW} stroke={INK} strokeWidth="1.2" />
    </svg>
  );
}

function NamedLabel({
  point,
  offset,
  text,
  fill = LIGHT,
}: {
  point: MapPoint;
  offset: LabelOffset;
  text: string;
  fill?: string;
}) {
  const distance = Math.hypot(offset.dx, offset.dy - 5);
  const x = point.x + offset.dx;
  const y = point.y + offset.dy;
  return (
    <g>
      {distance > 16 ? (
        <line x1={point.x} y1={point.y} x2={x} y2={y - 4} stroke={LIGHT} strokeOpacity="0.45" strokeWidth="1" />
      ) : null}
      <text
        x={x}
        y={y}
        textAnchor={offset.dx >= 0 ? "start" : "end"}
        fontSize="13"
        fontWeight="600"
        fill={fill}
        stroke={INK}
        strokeWidth="3"
        paintOrder="stroke"
      >
        {text}
      </text>
    </g>
  );
}

function MovingDots({ path, live, reduce, index }: { path: string; live: boolean; reduce: boolean; index: number }) {
  if (!live || reduce) return null;
  const duration = 5 + index * 0.7;
  return (
    <>
      {[0, 1].map((copy) => (
        <circle key={copy} r="4.5" fill={YELLOW} stroke={INK} strokeWidth="1.5">
          <animateMotion dur={`${duration}s`} begin={`${-copy * (duration / 2)}s`} repeatCount="indefinite" path={path} />
        </circle>
      ))}
    </>
  );
}

function HubMark({ point }: { point: MapPoint }) {
  return (
    <g>
      <circle cx={point.x} cy={point.y} r="18" fill={YELLOW} opacity="0.22" />
      <circle cx={point.x} cy={point.y} r="8" fill={YELLOW} stroke={INK} strokeWidth="2" />
    </g>
  );
}

function ServiceMap({
  service,
  spanish,
  live,
  reduce,
  labelFor,
}: {
  service: ServiceMap;
  spanish: boolean;
  live: boolean;
  reduce: boolean;
  labelFor: (key: string) => string;
}) {
  const layout = mapLayout(service.frame);
  const hub = layout.project(MAP_HUB.lon, MAP_HUB.lat);
  const pattern = service.pattern;

  const lines: Array<{ key: string; d: string; yellow: boolean; dashed: boolean }> = [];
  const motions: Array<{ key: string; d: string; index: number }> = [];
  const marks: Array<{ key: string; node: ReactNode }> = [];
  const names: Array<{ key: string; node: ReactNode }> = [];
  const placeName = (point: NamedPoint, projected: MapPoint) => {
    if (!point.label && !point.labelEs) return;
    names.push({
      key: point.nameKey,
      node: <NamedLabel point={projected} offset={labelOffset(point, spanish)} text={labelFor(point.nameKey)} />,
    });
  };

  if (pattern.kind === "hub") {
    pattern.cities.forEach((city, index) => {
      const point = layout.project(city.lon, city.lat);
      const path = curve(hub, point, hubFactor(city, index));
      const yellow = city.northeast === true;
      lines.push({ key: city.nameKey, d: path, yellow, dashed: !yellow });
      motions.push({ key: city.nameKey, d: path, index });
      marks.push({
        key: city.nameKey,
        node: <circle cx={point.x} cy={point.y} r="6" fill={INK} stroke={LIGHT} strokeWidth="1.6" />,
      });
      placeName(city, point);
    });
  } else if (pattern.kind === "multiStop") {
    pattern.routes.forEach((route, routeIndex) => {
      const points = [hub, ...route.map((stop) => layout.project(stop.lon, stop.lat))];
      const path = chain(points, routeIndex === 1 ? -0.5 : 0.5);
      const key = route[0]?.nameKey ?? `route-${routeIndex}`;
      lines.push({ key, d: path, yellow: true, dashed: false });
      motions.push({ key, d: path, index: routeIndex });
      route.forEach((stop) => {
        const point = layout.project(stop.lon, stop.lat);
        marks.push({
          key: stop.nameKey,
          node: <rect x={point.x - 4.5} y={point.y - 4.5} width="9" height="9" fill={INK} stroke={LIGHT} strokeWidth="1.6" />,
        });
        placeName(stop, point);
      });
    });
  } else if (pattern.kind === "ports") {
    pattern.ports.forEach((port) => {
      const point = layout.project(port.lon, port.lat);
      if (port.inland) {
        const inland = layout.project(port.inland.lon, port.inland.lat);
        lines.push({ key: port.nameKey, d: curve(point, inland, -1), yellow: true, dashed: false });
        marks.push({
          key: `${port.nameKey}-inland`,
          node: <circle cx={inland.x} cy={inland.y} r="3.5" fill={LIGHT} />,
        });
      }
      marks.push({
        key: port.nameKey,
        node: <circle data-port cx={point.x} cy={point.y} r="4.5" fill={YELLOW} stroke={INK} strokeWidth="1.2" />,
      });
      placeName(port, point);
    });
  } else {
    const groups = new Map<string, { crossing: MapPoint; lanes: typeof pattern.lanes }>();
    for (const lane of pattern.lanes) {
      const key = `${lane.crossing.lon},${lane.crossing.lat}`;
      const group = groups.get(key) ?? { crossing: layout.project(lane.crossing.lon, lane.crossing.lat), lanes: [] };
      group.lanes.push(lane);
      groups.set(key, group);
    }
    [...groups.values()].forEach((group, groupIndex) => {
      const key = `${group.crossing.x}-${group.crossing.y}`;
      const toCrossing = curve(hub, group.crossing, group.lanes[0].bend);
      lines.push({ key, d: toCrossing, yellow: false, dashed: true });
      motions.push({ key, d: toCrossing, index: groupIndex });
      marks.push({
        key,
        node: (
          <rect
            x={group.crossing.x - 5}
            y={group.crossing.y - 5}
            width="10"
            height="10"
            transform={`rotate(45 ${group.crossing.x} ${group.crossing.y})`}
            fill={YELLOW}
            stroke={INK}
            strokeWidth="1.6"
          />
        ),
      });
      group.lanes.forEach((lane, laneIndex) => {
        const point = layout.project(lane.lon, lane.lat);
        const path = curve(group.crossing, point, 0.2);
        lines.push({ key: lane.nameKey, d: path, yellow: true, dashed: false });
        motions.push({ key: lane.nameKey, d: path, index: groupIndex + laneIndex + 1 });
        marks.push({
          key: lane.nameKey,
          node: <circle cx={point.x} cy={point.y} r="6" fill={INK} stroke={LIGHT} strokeWidth="1.6" />,
        });
        placeName(lane, point);
      });
    });
  }

  return (
    <>
      {lines.map((line) => (
        <path
          key={line.key}
          d={line.d}
          fill="none"
          stroke={line.yellow ? YELLOW : LIGHT}
          strokeOpacity={line.yellow ? 0.95 : 0.45}
          strokeWidth="1.6"
          strokeDasharray={line.dashed ? "3 5" : undefined}
        />
      ))}
      {motions.map((motion) => (
        <MovingDots key={motion.key} path={motion.d} live={live} reduce={reduce} index={motion.index} />
      ))}
      {marks.map((mark) => (
        <g key={mark.key}>{mark.node}</g>
      ))}
      {pattern.kind === "ports" ? (
        <g>
          <rect x="16" y="392" width="176" height="58" rx="8" fill={INK} fillOpacity="0.72" stroke={LIGHT} strokeOpacity="0.35" />
          {pattern.insetKeys.map((key, insetIndex) => (
            <g key={key}>
              <circle data-port cx="32" cy={410 + insetIndex * 18} r="4.5" fill={YELLOW} stroke={INK} strokeWidth="1.2" />
              <text x="44" y={414 + insetIndex * 18} fontSize="13" fontWeight="600" fill={LIGHT}>
                {labelFor(key)}
              </text>
            </g>
          ))}
        </g>
      ) : null}
      {service.hubLabel ? <HubMark point={hub} /> : null}
      {names.map((name) => (
        <g key={name.key}>{name.node}</g>
      ))}
      {service.hubLabel ? <NamedLabel point={hub} offset={service.hubLabel} text={labelFor(MAP_HUB.labelKey)} fill={YELLOW} /> : null}
    </>
  );
}

export function TransportationSection() {
  const { t, locale } = useTranslation();
  const [index, setIndex] = useState(0);
  const [reduce, setReduce] = useState(false);
  const [live, setLive] = useState(false);
  const rootRef = useRef<HTMLElement>(null);
  const tickRef = useRef<HTMLElement>(null);
  const indexRef = useRef(0);
  const pinnedRef = useRef(false);
  const service = SERVICE_MAPS[index];
  const spanish = locale === "es";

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
    <section ref={rootRef} id="red" data-page-section data-landing-scene="map" className="flex min-h-[100svh] flex-col justify-center px-6 py-20 min-[1101px]:py-8 min-[961px]:px-8">
      <div className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-8 min-[1101px]:grid-cols-[0.9fr_1.2fr] min-[1101px]:gap-10">
        <div className="min-w-0">
          <div data-dot-anchor data-word={t("landing.stage.words.transportation")} aria-hidden className="h-[clamp(84px,10vw,124px)] w-full" />
          <h2 className="mt-1.5 text-[clamp(26px,2.6vw,36px)] font-semibold leading-[1.15] tracking-[-0.02em]">{t("landing.stage.transport.title")}</h2>
          <p className="mt-3 min-h-[3rem] text-[16.5px] text-grafito-d2">{t("landing.stage.transport.lead")}</p>
          <div role="tablist" className="mt-4 flex min-h-[22.5rem] flex-col gap-1">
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
                  className={`relative grid grid-cols-[40px_1fr] items-center gap-3 rounded-[14px] border px-3 py-2 text-left ${
                    selected ? "border-grafito-line bg-grafito-ink2" : "border-transparent hover:bg-grafito-ink2"
                  }`}
                >
                  <span className={`grid h-10 w-10 place-items-center rounded-xl ${selected ? "bg-cabina-y text-grafito-ink" : "bg-grafito-ink3 text-grafito-d2"}`}>
                    <Icon className="h-5 w-5" aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <span className="flex flex-wrap items-baseline gap-x-2">
                      <b className="text-[16px] font-semibold">{t(item.nameKey)}</b>
                      <span className="text-[13px] text-grafito-d2">{t(item.scopeKey)}</span>
                    </span>
                    {selected ? <span className="mt-0.5 block text-[13px] leading-snug text-grafito-d2">{t(item.textKey)}</span> : null}
                  </span>
                  <span className={`absolute bottom-1 left-[64px] right-3 h-0.5 overflow-hidden rounded-sm bg-grafito-ink3 ${selected ? "opacity-100" : "opacity-0"}`}>
                    <i ref={selected ? tickRef : undefined} className="block h-full w-0 bg-cabina-y" />
                  </span>
                </button>
              );
            })}
          </div>
          <a href="#equipo" className="mt-2 flex max-w-[320px] items-center gap-3 rounded-xl border border-grafito-line py-1.5 pl-1.5 pr-3 hover:border-grafito-line2 hover:bg-grafito-ink2">
            <img src="/images/landing/team/santiago.png" alt="" className="h-[38px] w-[38px] rounded-full object-cover" />
            <span>
              <b className="block text-sm font-semibold">{t("landing.stage.transport.owner.name")}</b>
              <span className="block text-[12.5px] text-grafito-d2">{t("landing.stage.transport.owner.role")}</span>
            </span>
          </a>
        </div>
        <div className="min-w-0 rounded-2xl border border-grafito-line bg-grafito-ink2/35 px-[18px] pb-3 pt-3">
          <div className="flex items-center justify-between px-1 pb-1">
            <b className="font-semibold">{t(service.nameKey)}</b>
            <span className="text-[13.5px] text-grafito-d2">{t(service.scopeKey)}</span>
          </div>
          <svg
            data-map-anchor
            data-map-frame={service.frame}
            viewBox={`0 0 ${MAP_VIEW.width} ${MAP_VIEW.height}`}
            role="img"
            aria-label={`${t(service.nameKey)}. ${t(service.scopeKey)}`}
            className="block h-auto w-full"
          >
            <ServiceMap service={service} spanish={spanish} live={live} reduce={reduce} labelFor={t} />
          </svg>
          <ul className="sr-only">
            {servicePlaces(service).map((key) => (
              <li key={key}>{t(key)}</li>
            ))}
          </ul>
          <div className="mt-2 flex min-h-8 flex-wrap items-center gap-1.5">
            {service.tagKeys.map((key) => (
              <span key={key} className="inline-flex items-center rounded-[8px] border border-grafito-line px-2.5 py-1 text-[12px] leading-none text-grafito-d1">
                {t(key)}
              </span>
            ))}
          </div>
          <p className="mt-1.5 flex min-h-8 flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px] leading-none text-grafito-d2">
            {service.legend.map((item) => (
              <span key={item.labelKey} className="inline-flex items-center gap-1.5">
                <LegendMark symbol={item.symbol} />
                {t(item.labelKey)}
              </span>
            ))}
          </p>
        </div>
      </div>
    </section>
  );
}
