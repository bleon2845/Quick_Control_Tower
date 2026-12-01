"use client";

import Image from "next/image";
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Info } from "lucide-react";
import { MotionToggle } from "@/features/landing/components/MotionToggle";
import { useAutoAdvance } from "@/features/landing/hooks/useAutoAdvance";
import { useLandingMotion } from "@/features/landing/hooks/useDotScenes";
import { useMaxWidth } from "@/features/landing/hooks/useMaxWidth";

export type ShowcaseView = {
  title: string;
  text: string;
  url: string;
  image?: string;
};

type ViewShowcaseProps = {
  group: string;
  listLabel: string;
  views: ShowcaseView[];
  exampleLabel: string;
  intro: ReactNode;
  after?: ReactNode;
  aside?: ReactNode;
  tight?: boolean;
};

function moveIndex(index: number, count: number, key: string) {
  if (key === "ArrowRight" || key === "ArrowDown") return (index + 1) % count;
  if (key === "ArrowLeft" || key === "ArrowUp") return (index - 1 + count) % count;
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return null;
}

export function ViewShowcase({ group, listLabel, views, exampleLabel, intro, after, aside, tight = false }: ViewShowcaseProps) {
  const { paused } = useLandingMotion();
  const horizontal = useMaxWidth("(max-width: 1100px)");
  const [index, setIndex] = useState(0);
  const [shown, setShown] = useState(0);
  const [failed, setFailed] = useState<Record<string, boolean>>({});
  const [near, setNear] = useState(false);
  const [armed, setArmed] = useState(false);
  const [pageOn, setPageOn] = useState(true);
  const [saveData, setSaveData] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const indexRef = useRef(0);
  const pinnedRef = useRef(false);

  useAutoAdvance({
    rootRef,
    count: views.length,
    interval: 6000,
    paused,
    pinnedRef,
    indexRef,
    onAdvance: setIndex,
    tickSelector: (value) => `[data-view-tick="${group}-${value}"]`,
  });

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const observer = new IntersectionObserver(([entry]) => {
      setNear(entry.isIntersecting);
      if (entry.isIntersecting) setArmed(true);
    }, { rootMargin: "240px", threshold: 0 });
    observer.observe(root);
    const onVisibility = () => setPageOn(!document.hidden);
    document.addEventListener("visibilitychange", onVisibility);
    const connection = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
    setSaveData(Boolean(connection?.saveData));
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  const select = (next: number, fromKeyboard = false) => {
    pinnedRef.current = true;
    indexRef.current = next;
    setIndex(next);
    if (!fromKeyboard) return;
    const tab = document.getElementById(`${group}-tab-${next}`);
    const list = document.getElementById(`${group}-tabs`);
    tab?.focus();
    if (list && tab && horizontal) {
      const left = tab.offsetLeft - (list.firstElementChild instanceof HTMLElement ? list.firstElementChild.offsetLeft : 0);
      list.scrollTo({ left: Math.max(0, left - 8), behavior: "auto" });
    }
  };

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const next = moveIndex(index, views.length, event.key);
    if (next === null) return;
    event.preventDefault();
    select(next, true);
  };

  const current = views[index];
  const visible = views[shown];
  const currentBroken = Boolean(current.image && failed[current.image]);
  const nextView = views[(shown + 1) % views.length];
  const preload = near && pageOn && !saveData ? nextView : null;

  const paint = (view: ShowcaseView, viewIndex: number, active: boolean) => {
    if (!view.image || failed[view.image]) return null;
    return (
      <Image
        key={`${view.url}-${active ? "on" : "wait"}`}
        src={view.image}
        alt={active ? `${view.title}. ${view.text}` : ""}
        fill
        sizes="(min-width: 1101px) 760px, 100vw"
        className={active ? "object-cover" : "object-cover opacity-0"}
        onLoad={() => {
          if (indexRef.current === viewIndex) setShown(viewIndex);
        }}
        onError={() => {
          setFailed((previous) => ({ ...previous, [view.image ?? ""]: true }));
        }}
      />
    );
  };

  return (
    <div ref={rootRef} className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-12 min-[1101px]:grid-cols-[400px_1fr]">
      <div className="min-w-0">
        {intro}
        <div
          id={`${group}-tabs`}
          role="tablist"
          aria-label={listLabel}
          aria-orientation={horizontal ? "horizontal" : "vertical"}
          className={`${tight ? "mt-2" : "mt-6"} flex w-full min-w-0 gap-0.5 overflow-x-auto min-[1101px]:flex-col`}
        >
        {views.map((view, viewIndex) => {
          const selected = viewIndex === index;
          return (
            <button
              key={view.url}
              id={`${group}-tab-${viewIndex}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`${group}-panel`}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(viewIndex)}
              onKeyDown={onKeyDown}
              className={`relative rounded-xl border px-3.5 pb-3 pt-2.5 text-left max-[1100px]:w-[220px] max-[1100px]:shrink-0 min-[1101px]:min-w-0 min-[1101px]:shrink ${
                selected ? "border-grafito-line bg-grafito-ink2" : "border-transparent hover:bg-grafito-ink2"
              }`}
            >
              <b className="block text-[15px] font-semibold">{view.title}</b>
              <span className={`mt-0.5 block text-[13.5px] ${selected ? "text-grafito-d2" : "text-grafito-d3"}`}>{view.text}</span>
              <span className={`absolute bottom-1.5 left-3.5 right-3.5 h-0.5 overflow-hidden rounded-sm bg-grafito-ink3 ${selected ? "opacity-100" : "opacity-0"}`}>
                <i data-view-tick={`${group}-${viewIndex}`} className="block h-full w-0 bg-cabina-y" />
              </span>
            </button>
          );
        })}
        </div>
        {after}
      </div>
      <div
        id={`${group}-panel`}
        role="tabpanel"
        aria-labelledby={`${group}-tab-${index}`}
        tabIndex={0}
        className="min-w-0 outline-none"
      >
        <div className="overflow-hidden rounded-2xl border border-grafito-line bg-cabina-s1 shadow-pop">
          <div className="flex h-10 items-center gap-2 border-b border-cabina-b1 bg-cabina-s2 px-3.5 max-[1023px]:h-12 max-[560px]:px-2.5">
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <span className="ml-3 flex h-[26px] min-w-0 max-w-[420px] flex-1 items-center gap-1.5 overflow-hidden rounded-[7px] border border-cabina-b1 bg-cabina-s1 px-2.5 text-[12.5px] text-cabina-t2">
              <Info className="h-3.5 w-3.5 shrink-0" aria-hidden />
              <span className="truncate">tower.quick.us/{current.url}</span>
            </span>
            <span className="ml-auto flex shrink-0 items-center gap-2 pl-2">
              <span className="text-xs text-cabina-t2">{exampleLabel}</span>
              <MotionToggle light />
            </span>
          </div>
          <div className="relative aspect-video bg-cabina-bg">
            {currentBroken ? (
              <div className="absolute inset-0 flex flex-col justify-end gap-1 p-4">
                <b className="text-sm font-semibold text-cabina-t1">{current.title}</b>
                <span className="text-[13px] text-cabina-t2">{current.text}</span>
              </div>
            ) : armed ? (
              <>
                {visible?.image ? paint(visible, shown, true) : null}
                {index !== shown && !currentBroken ? paint(current, index, false) : null}
              </>
            ) : null}
            {armed && preload?.image && preload.image !== visible?.image && preload.image !== current.image ? (
              <Image src={preload.image} alt="" fill sizes="(min-width: 1101px) 760px, 100vw" className="pointer-events-none opacity-0" aria-hidden />
            ) : null}
          </div>
        </div>
        {aside}
      </div>
    </div>
  );
}
