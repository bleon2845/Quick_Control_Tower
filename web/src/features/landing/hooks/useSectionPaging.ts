"use client";

import { useEffect } from "react";

function pagingEnabled() {
  return window.innerWidth > 1100 && !window.matchMedia("(pointer: coarse)").matches;
}

function reduced() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function blocked() {
  if (!pagingEnabled()) return true;
  const openDialog = document.querySelector("[role='dialog'][aria-modal='true'], [role='dialog'][aria-hidden='false']");
  return openDialog !== null;
}

function stops() {
  const points = [...document.querySelectorAll<HTMLElement>("[data-page-section]")]
    .filter((section) => section.offsetParent !== null)
    .map((section) => Math.round(section.getBoundingClientRect().top + window.scrollY));
  points.push(document.documentElement.scrollHeight - window.innerHeight);
  return [...new Set(points)].sort((left, right) => left - right);
}

function tweenTo(targetY: number) {
  const limit = document.documentElement.scrollHeight - window.innerHeight;
  const y = Math.max(0, Math.min(Math.round(targetY), limit));
  const start = window.scrollY;
  const distance = y - start;
  if (Math.abs(distance) < 2) return;
  if (reduced()) {
    window.scrollTo(0, y);
    return;
  }
  const started = performance.now();
  const ease = (progress: number) => (progress < 0.5 ? 4 * progress ** 3 : 1 - ((-2 * progress + 2) ** 3) / 2);
  const step = (now: number) => {
    const progress = Math.min(1, (now - started) / 900);
    window.scrollTo(0, start + distance * ease(progress));
    if (progress < 1) window.requestAnimationFrame(step);
  };
  window.requestAnimationFrame(step);
}

function pageStep(direction: number) {
  const points = stops();
  const y = window.scrollY;
  let target: number | undefined;
  if (direction > 0) {
    target = points.find((point) => point > y + 4);
    if (target === undefined) return;
    if (target - y > window.innerHeight * 1.15) target = y + window.innerHeight * 0.85;
  } else {
    const previous = points.filter((point) => point < y - 4);
    target = previous.length > 0 ? previous[previous.length - 1] : 0;
    if (y - target > window.innerHeight * 1.15) target = y - window.innerHeight * 0.85;
  }
  tweenTo(target);
}

export function useSectionPaging() {
  useEffect(() => {
    let lastWheel = 0;
    let animating = false;

    const onWheel = (event: WheelEvent) => {
      if (blocked() || event.ctrlKey) return;
      event.preventDefault();
      const now = performance.now();
      const gap = now - lastWheel;
      lastWheel = now;
      if (animating || Math.abs(event.deltaY) < 6 || (gap < 420 && Math.abs(event.deltaY) < 60)) return;
      animating = true;
      pageStep(Math.sign(event.deltaY));
      window.setTimeout(() => {
        animating = false;
      }, reduced() ? 0 : 900);
    };

    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      const typing = target instanceof HTMLElement && /INPUT|TEXTAREA|SELECT/.test(target.tagName);
      if (typing) return;
      if (blocked()) return;
      if (target instanceof HTMLElement && target.tagName === "BUTTON" && event.key === " ") return;
      const down = event.key === "ArrowDown" || event.key === "PageDown" || event.key === " ";
      const up = event.key === "ArrowUp" || event.key === "PageUp";
      if (down || up) {
        event.preventDefault();
        if (!animating) {
          animating = true;
          pageStep(down ? 1 : -1);
          window.setTimeout(() => {
            animating = false;
          }, reduced() ? 0 : 900);
        }
        return;
      }
      if (event.key === "Home") {
        event.preventDefault();
        tweenTo(0);
      } else if (event.key === "End") {
        event.preventDefault();
        tweenTo(document.documentElement.scrollHeight);
      }
    };

    const onClick = (event: MouseEvent) => {
      const link = (event.target as HTMLElement | null)?.closest("a[href^='#']");
      if (!(link instanceof HTMLAnchorElement)) return;
      const id = link.getAttribute("href")?.slice(1);
      const section = id ? document.getElementById(id) : null;
      if (!section || !pagingEnabled()) return;
      event.preventDefault();
      tweenTo(section.getBoundingClientRect().top + window.scrollY);
    };

    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    document.addEventListener("click", onClick);
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("click", onClick);
    };
  }, []);
}
