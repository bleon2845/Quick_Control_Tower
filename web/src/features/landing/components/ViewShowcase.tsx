"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Info } from "lucide-react";

export type ShowcaseView = {
  title: string;
  text: string;
  url: string;
  image?: string;
  durationMs?: number;
  render?: (playing: boolean) => ReactNode;
};

type ViewShowcaseProps = {
  views: ShowcaseView[];
  exampleLabel: string;
  intro: ReactNode;
  after?: ReactNode;
  aside?: ReactNode;
};

export function ViewShowcase({ views, exampleLabel, intro, after, aside }: ViewShowcaseProps) {
  const [index, setIndex] = useState(0);
  const [live, setLive] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const indexRef = useRef(0);
  const pinnedRef = useRef(false);
  const durationsRef = useRef<number[]>([]);
  durationsRef.current = views.map((view) => view.durationMs ?? 6000);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let visible = false;
    let started = performance.now();
    let frame = 0;
    const stop = () => {
      window.cancelAnimationFrame(frame);
      frame = 0;
    };
    const loop = (now: number) => {
      if (document.hidden || pinnedRef.current || !visible || reduce) {
        frame = 0;
        return;
      }
      frame = window.requestAnimationFrame(loop);
      const progress = (now - started) / (durationsRef.current[indexRef.current] ?? 6000);
      const bar = root.querySelector<HTMLElement>(`[data-view-tick="${indexRef.current}"]`);
      if (bar) bar.style.width = `${Math.min(100, progress * 100)}%`;
      if (progress >= 1) {
        const next = (indexRef.current + 1) % views.length;
        indexRef.current = next;
        setIndex(next);
        started = now;
      }
    };
    const start = () => {
      if (frame || reduce || document.hidden || !visible) return;
      started = performance.now();
      frame = window.requestAnimationFrame(loop);
    };
    const onVisibility = () => {
      setLive(visible && !document.hidden);
      if (document.hidden) stop();
      else start();
    };
    const watching = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting && !visible) started = performance.now();
      visible = entry.isIntersecting;
      setLive(entry.isIntersecting && !document.hidden);
      if (visible) start();
      else stop();
    }, { threshold: 0.35 });
    watching.observe(root);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      stop();
      watching.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [views.length]);

  const select = (next: number) => {
    pinnedRef.current = true;
    indexRef.current = next;
    setIndex(next);
  };

  const current = views[index];

  return (
    <div ref={rootRef} className="mx-auto grid w-full min-w-0 max-w-[1280px] items-center gap-12 min-[1101px]:grid-cols-[400px_1fr]">
      <div className="min-w-0">
        {intro}
        <div role="tablist" className="mt-6 flex w-full min-w-0 gap-0.5 overflow-x-auto min-[1101px]:flex-col">
        {views.map((view, viewIndex) => {
          const selected = viewIndex === index;
          return (
            <button
              key={view.url}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => select(viewIndex)}
              className={`relative rounded-xl border px-3.5 pb-3 pt-2.5 text-left max-[1100px]:w-[220px] max-[1100px]:shrink-0 min-[1101px]:min-w-0 min-[1101px]:shrink ${
                selected ? "border-grafito-line bg-grafito-ink2" : "border-transparent hover:bg-grafito-ink2"
              }`}
            >
              <b className="block text-[15px] font-semibold">{view.title}</b>
              <span className={`mt-0.5 block text-[13.5px] ${selected ? "text-grafito-d2" : "text-grafito-d3"}`}>{view.text}</span>
              <span className={`absolute bottom-1.5 left-3.5 right-3.5 h-0.5 overflow-hidden rounded-sm bg-grafito-ink3 ${selected ? "opacity-100" : "opacity-0"}`}>
                <i data-view-tick={viewIndex} className="block h-full w-0 bg-cabina-y" />
              </span>
            </button>
          );
        })}
        </div>
        {after}
      </div>
      <div className="min-w-0">
        <div className="overflow-hidden rounded-2xl border border-grafito-line bg-cabina-s1 shadow-pop">
          <div className="flex h-10 items-center gap-2 border-b border-cabina-b1 bg-cabina-s2 px-3.5 max-[560px]:px-2.5">
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <i className="h-2.5 w-2.5 rounded-full bg-cabina-b2" aria-hidden />
            <span className="ml-3 flex h-[26px] min-w-0 max-w-[420px] flex-1 items-center gap-1.5 overflow-hidden rounded-[7px] border border-cabina-b1 bg-cabina-s1 px-2.5 text-[12.5px] text-cabina-t3">
              <Info className="h-3.5 w-3.5 shrink-0" aria-hidden />
              <span className="truncate">controltower.quick.us/{current.url}</span>
            </span>
            <span className="ml-auto shrink-0 pl-2 text-xs text-cabina-t3">{exampleLabel}</span>
          </div>
          <div className="relative aspect-video bg-cabina-bg">
            {views.map((view, viewIndex) => {
              const shown = viewIndex === index;
              const frameClass = `absolute inset-0 h-full w-full motion-reduce:transition-none ${shown ? "opacity-100" : "pointer-events-none opacity-0"}`;
              if (view.render) {
                return (
                  <div key={view.url} className={frameClass}>
                    {view.render(shown && live)}
                  </div>
                );
              }
              if (!view.image) return null;
              return (
                <img key={view.url} src={view.image} alt={view.title} className={`${frameClass} object-cover`} />
              );
            })}
          </div>
        </div>
        {aside}
      </div>
    </div>
  );
}
