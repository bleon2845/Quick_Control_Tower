"use client";

import type { ReactNode } from "react";

export type ChartSkeletonVariant = "bar" | "line" | "pie" | "combo";

type ChartSkeletonProps = {
  height: string;
  variant?: ChartSkeletonVariant;
};

function BarSkeleton() {
  return (
    <div className="flex h-full items-end gap-1.5 sm:gap-2">
      {[38, 62, 44, 78, 52, 68, 48, 72, 56].map((h, i) => (
        <div
          key={i}
          className="flex-1 rounded-t bg-ledger-neutral-bg"
          style={{ height: `${h}%`, animationDelay: `${i * 60}ms` }}
        />
      ))}
    </div>
  );
}

function LineSkeleton() {
  return (
    <div className="relative h-full">
      <svg className="h-full w-full" preserveAspectRatio="none" viewBox="0 0 400 120">
        <polyline
          fill="none"
          stroke="#E8E4DA"
          strokeWidth="2"
          points="0,90 50,70 100,75 150,45 200,55 250,30 300,40 350,20 400,35"
        />
        <polyline
          fill="none"
          stroke="#D9D4C8"
          strokeWidth="2"
          points="0,100 50,85 100,80 150,65 200,70 250,50 300,55 350,42 400,48"
        />
      </svg>
    </div>
  );
}

function PieSkeleton() {
  return (
    <div className="flex h-full items-center justify-center gap-6">
      <div className="relative h-32 w-32 rounded-full border-[14px] border-ledger-rule-soft sm:h-36 sm:w-36">
        <div className="absolute inset-0 rounded-full border-[14px] border-transparent border-t-ledger-ink/30 border-r-ledger-neutral" />
      </div>
      <div className="hidden flex-col gap-2 sm:flex">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="flex items-center gap-2">
            <div className="h-2 w-2 rounded-full bg-ledger-neutral" />
            <div className="h-2 w-16 rounded bg-ledger-rule-soft" />
          </div>
        ))}
      </div>
    </div>
  );
}

function ComboSkeleton() {
  return (
    <div className="flex h-full flex-col gap-2">
      <div className="flex flex-1 items-end gap-1.5">
        {[45, 70, 55, 82, 60].map((h, i) => (
          <div key={i} className="flex-1 rounded-t bg-ledger-neutral-bg" style={{ height: `${h}%` }} />
        ))}
      </div>
      <div className="h-px bg-ledger-rule-soft" />
      <div className="h-8">
        <LineSkeleton />
      </div>
    </div>
  );
}

const VARIANTS: Record<ChartSkeletonVariant, () => ReactNode> = {
  bar: BarSkeleton,
  line: LineSkeleton,
  pie: PieSkeleton,
  combo: ComboSkeleton,
};

export default function ChartSkeleton({ height, variant = "bar" }: ChartSkeletonProps) {
  const Body = VARIANTS[variant];
  return (
    <div
      className="animate-pulse rounded-[6px] border border-ledger-rule bg-ledger-paper p-4"
      style={{ height }}
      aria-hidden
    >
      <div className="mb-4 flex items-center justify-between">
        <div className="h-3 w-1/3 rounded bg-ledger-neutral-bg" />
        <div className="h-2 w-12 rounded bg-ledger-rule-soft" />
      </div>
      <div className="h-[calc(100%-2rem)]">{Body()}</div>
    </div>
  );
}
