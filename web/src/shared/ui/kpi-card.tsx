import type { LucideIcon } from "lucide-react";

const focus =
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y focus-visible:ring-offset-2";

type KpiCardProps = {
  label: string;
  value: string;
  footnote: string;
  icon: LucideIcon;
  highlighted?: boolean;
};

export function KpiCard({ label, value, footnote, icon: Icon, highlighted = false }: KpiCardProps) {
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
      </div>
      <p className="mt-3 text-[28px] font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums">
        {value}
      </p>
      <p className="mt-2 text-[11.5px] text-cabina-t3">{footnote}</p>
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

export const cabinaFocus = focus;
