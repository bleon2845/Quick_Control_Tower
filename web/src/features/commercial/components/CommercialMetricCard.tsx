import type { ReactNode } from "react";

type CommercialMetricCardProps = {
  title: string;
  value: string;
  subtitle?: string;
  accentColor?: string;
  className?: string;
};

function edge(accentColor?: string): string {
  if (accentColor === "#34D399" || accentColor === "#1F6F4A") return "border-l-cabina-pos";
  if (accentColor === "#FDD402" || accentColor === "#D9A800") return "border-l-cabina-y";
  if (accentColor === "#A8332B" || accentColor === "#FF5C5C") return "border-l-cabina-neg";
  return "border-l-cabina-t3";
}

export function CommercialMetricCard({ title, value, subtitle, accentColor, className = "" }: CommercialMetricCardProps) {
  return (
    <article className={`flex h-full min-w-0 flex-col rounded-xl border border-cabina-b1 border-l-4 bg-cabina-s1 p-4 shadow-card ${edge(accentColor)} ${className}`}>
      <p className="truncate text-[12.5px] font-medium text-cabina-t2">{title}</p>
      <p className="mt-2 text-[22px] font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums">{value}</p>
      {subtitle ? <p className="mt-2 text-[12px] text-cabina-t2">{subtitle}</p> : null}
    </article>
  );
}

export function CommercialMetricRow({ children }: { children: ReactNode }) {
  return (
    <div className="mb-3 overflow-x-auto">
      <div className="grid w-max min-w-full gap-2" style={{ gridAutoFlow: "column", gridAutoColumns: "minmax(12rem, 1fr)" }}>
        {children}
      </div>
    </div>
  );
}
