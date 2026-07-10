"use client";

import { memo } from "react";
import { formatNumber } from "@/lib/kpiFormat";
import type { OperationalOverviewAccent } from "@/types/operational-overview";

type OperationalStatusCardProps = {
  label: string;
  orderCount: number;
  itemQuantitySum: number;
  itemSkuSum: number;
  avgDurationLabel?: string | null;
  accent: OperationalOverviewAccent;
  unitsLabel: string;
  skuLabel: string;
};

const accentStyles = {
  yellow: {
    card: "border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/15 to-quick-black/60",
    value: "text-quick-yellow",
    dot: "bg-quick-yellow",
    detail: "text-quick-yellow/80",
  },
  green: {
    card: "border-emerald-400/35 bg-gradient-to-br from-emerald-400/10 to-quick-black/60",
    value: "text-emerald-400",
    dot: "bg-emerald-400",
    detail: "text-emerald-400/80",
  },
  red: {
    card: "border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60",
    value: "text-red-400",
    dot: "bg-red-400",
    detail: "text-red-400/80",
  },
} as const;

export default memo(function OperationalStatusCard({
  label,
  orderCount,
  itemQuantitySum,
  itemSkuSum,
  avgDurationLabel,
  accent,
  unitsLabel,
  skuLabel,
}: OperationalStatusCardProps) {
  const style = accentStyles[accent];

  return (
    <div className={`relative overflow-hidden rounded-xl border p-4 sm:p-5 ${style.card}`}>
      <span className={`absolute right-3 top-3 h-2 w-2 rounded-full ${style.dot} opacity-80`} />
      <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
        {label}
      </p>

      <div className="mt-2 flex items-end justify-between gap-2">
        {avgDurationLabel ? (
          <p className={`min-w-0 text-sm font-semibold leading-tight ${style.detail}`}>
            {avgDurationLabel}
          </p>
        ) : (
          <span className="min-w-0" />
        )}
        <p className={`shrink-0 font-display text-2xl font-bold leading-none sm:text-3xl ${style.value}`}>
          {formatNumber(orderCount)}
        </p>
      </div>

      <div className={`mt-3 space-y-1 text-xs font-medium ${style.detail}`}>
        <p>
          {unitsLabel}: {formatNumber(itemQuantitySum)}
        </p>
        <p>
          {skuLabel}: {formatNumber(itemSkuSum)}
        </p>
      </div>
    </div>
  );
});
