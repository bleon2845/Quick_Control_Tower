import type { LucideIcon } from "lucide-react";

const focus =
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y focus-visible:ring-offset-2";

type KpiCardProps = {
  label: string;
  value: string;
  footnote: string;
  icon: LucideIcon;
  highlighted?: boolean;
  delta?: string;
  deltaTone?: "pos" | "neg";
  spark?: number[];
};

export function KpiCard({ label, value, footnote, icon: Icon, highlighted = false, delta, deltaTone = "pos", spark }: KpiCardProps) {
  return (
    <article
      className={`rounded-xl border p-[14px_16px_12px] shadow-card ${
        highlighted ? "cabina-kpi-hot" : "border-cabina-b1 bg-cabina-s1"
      }`}
    >
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
              highlighted ? "bg-cabina-y text-cabina-on-y" : "bg-cabina-s3 text-cabina-t1"
            }`}
          >
            <Icon className="h-[15px] w-[15px]" strokeWidth={1.9} aria-hidden />
          </span>
          <p className="truncate text-[12.5px] font-medium text-cabina-t2">{label}</p>
        </div>
        {delta ? (
          <span className={`inline-flex h-5 items-center rounded-md border px-2 text-[12px] font-medium ${deltaTone === "neg" ? "cabina-tone-neg" : "cabina-tone-pos"}`}>
            {delta}
          </span>
        ) : null}
      </div>
      <div className="mt-3 flex items-end justify-between gap-3">
        <p className="text-[28px] font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums">{value}</p>
        {spark && spark.length > 1 ? <Sparkline values={spark} highlighted={highlighted} /> : null}
      </div>
      <p className="mt-2 text-[11.5px] text-cabina-t2">{footnote}</p>
    </article>
  );
}

export function KpiCardSkeleton() {
  return (
    <div className="rounded-xl border border-cabina-b1 bg-cabina-s1 p-[14px_16px_12px] shadow-card" aria-hidden>
      <div className="h-7 w-2/3 animate-pulse rounded-md bg-cabina-s3" />
      <div className="mt-3 h-7 w-1/2 animate-pulse rounded-md bg-cabina-s3" />
      <div className="mt-3 h-3 w-1/3 animate-pulse rounded-md bg-cabina-s3" />
    </div>
  );
}

function Sparkline({ values, highlighted }: { values: number[]; highlighted: boolean }) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const width = 96;
  const height = 28;
  const points = values
    .map((value, index) => {
      const x = (index / (values.length - 1)) * width;
      const y = height - ((value - min) / span) * (height - 4) - 2;
      return `${x},${y}`;
    })
    .join(" ");
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden className={highlighted ? "text-cabina-y" : "text-cabina-chart-trend"}>
      <polyline fill="none" stroke="currentColor" strokeWidth="1.6" points={points} />
    </svg>
  );
}

export const cabinaFocus = focus;
