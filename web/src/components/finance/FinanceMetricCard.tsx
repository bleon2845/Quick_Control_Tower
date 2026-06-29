"use client";

import { formatNumber } from "@/lib/kpiFormat";

type FinanceMetricCardProps = {
  title: string;
  value: string;
  accentColor?: string;
  lines?: string[];
  subtitle?: string;
  compact?: boolean;
};

export default function FinanceMetricCard({
  title,
  value,
  accentColor = "#FDD402",
  lines = [],
  subtitle,
  compact = false,
}: FinanceMetricCardProps) {
  const isWhite = accentColor.toUpperCase() === "#FFFFFF";

  return (
    <div
      className={`relative w-full min-w-0 overflow-hidden rounded-xl border ${compact ? "p-3" : "p-4 sm:p-5"}`}
      style={{
        borderColor: isWhite ? "rgba(255,255,255,0.15)" : `${accentColor}55`,
        background: isWhite
          ? "linear-gradient(135deg, rgba(255,255,255,0.08), rgba(0,0,0,0.5))"
          : `linear-gradient(135deg, ${accentColor}22, rgba(0,0,0,0.55))`,
      }}
    >
      <span
        className="absolute right-3 top-3 h-2 w-2 rounded-full opacity-80"
        style={{ backgroundColor: accentColor }}
      />
      <p className={`pr-4 font-semibold uppercase tracking-widest text-quick-gray-light ${compact ? "text-[9px]" : "text-[10px]"}`}>
        {title}
      </p>
      <p
        className={`mt-1.5 font-display font-bold leading-none ${compact ? "text-lg" : "mt-2 text-2xl sm:text-3xl"}`}
        style={{ color: isWhite ? "#FFFFFF" : accentColor }}
      >
        {value}
      </p>
      {subtitle && (
        <p
          className={`${compact ? "mt-1 text-[10px]" : "mt-2 text-xs"}`}
          style={{ color: isWhite ? "rgba(255,255,255,0.75)" : `${accentColor}cc` }}
        >
          {subtitle}
        </p>
      )}
      {lines.map((line) => (
        <p
          key={line}
          className={`${compact ? "mt-0.5 text-[10px]" : "mt-1 text-xs"}`}
          style={{ color: isWhite ? "rgba(255,255,255,0.7)" : `${accentColor}aa` }}
        >
          {line}
        </p>
      ))}
    </div>
  );
}

export function formatUsd(value: number): string {
  return `$${formatNumber(value)}`;
}

export function FinanceMetricCardRow({ children }: { children: React.ReactNode }) {
  return (
    <div className="mb-6 grid w-full grid-cols-[repeat(auto-fit,minmax(120px,1fr))] gap-2">
      {children}
    </div>
  );
}

export function avgGrowthLabel(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return "Avg. growth: —";
  return `Avg. growth: ${pct >= 0 ? "+" : ""}${pct.toFixed(1)}%`;
}
