"use client";

import { memo } from "react";

type KpiCardProps = {
  label: string;
  value: string;
  sublabel?: string;
  accent?: "yellow" | "green" | "red" | "neutral";
  plain?: boolean;
};

const accentStyles = {
  yellow: {
    card: "border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/15 to-quick-black/60",
    value: "text-quick-yellow",
    dot: "bg-quick-yellow",
  },
  green: {
    card: "border-emerald-400/35 bg-gradient-to-br from-emerald-400/10 to-quick-black/60",
    value: "text-emerald-400",
    dot: "bg-emerald-400",
  },
  red: {
    card: "border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60",
    value: "text-red-400",
    dot: "bg-red-400",
  },
  neutral: {
    card: "border-white/10 bg-gradient-to-br from-white/5 to-quick-black/60",
    value: "text-white",
    dot: "bg-quick-gray-light",
  },
};

export default memo(function KpiCard({ label, value, sublabel, accent = "neutral", plain = false }: KpiCardProps) {
  const style = accentStyles[accent];

  if (plain) {
    return (
      <div className="rounded-xl border border-white/10 bg-quick-black/40 p-4 sm:p-5">
        <p className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
        <p className="mt-2 font-display text-2xl font-bold leading-none text-white sm:text-3xl">{value}</p>
        {sublabel && <p className="mt-2 text-xs text-quick-gray-light">{sublabel}</p>}
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-xl border p-4 sm:p-5 ${style.card}`}>
      <span className={`absolute right-3 top-3 h-2 w-2 rounded-full ${style.dot} opacity-80`} />
      <p className="pr-4 text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">{label}</p>
      <p className={`mt-2 font-display text-2xl font-bold leading-none sm:text-3xl ${style.value}`}>{value}</p>
      {sublabel && <p className="mt-2 text-xs text-quick-gray-light">{sublabel}</p>}
    </div>
  );
});
export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-4 mt-6 border-b border-quick-yellow/20 pb-2 font-display text-base font-bold uppercase tracking-wide text-quick-yellow sm:text-lg">
      {children}
    </h2>
  );
}

export function HelpPanel({ title, body }: { title: string; body: string }) {
  return (
    <div className="mt-4 rounded-xl border border-blue-400/20 bg-blue-400/5 p-4 text-sm">
      <p className="font-semibold text-blue-300">{title}</p>
      <p className="mt-2 whitespace-pre-wrap text-quick-gray-light">{body.replace(/\*\*/g, "")}</p>
    </div>
  );
}

export function KpiGrid({ children, cols = 3 }: { children: React.ReactNode; cols?: 3 | 4 | 5 }) {
  const colClass =
    cols === 5
      ? "sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
      : cols === 4
        ? "sm:grid-cols-2 lg:grid-cols-4"
        : "sm:grid-cols-2 lg:grid-cols-3";

  return <div className={`grid gap-3 ${colClass}`}>{children}</div>;
}
