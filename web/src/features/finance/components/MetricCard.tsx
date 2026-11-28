import { Children, type ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { StatusBadge, type BadgeTone } from "@/shared/ui/status-badge";
import { cardGrowthTone, cardProgressPct } from "@/features/finance/model/format";

const EDGE: Record<BadgeTone, string> = {
  pos: "border-l-cabina-pos",
  neg: "border-l-cabina-neg",
  y: "border-l-cabina-y",
  warn: "border-l-cabina-warn",
  info: "border-l-cabina-info",
  n: "border-l-cabina-t3",
};

const CHIP: Record<BadgeTone, string> = {
  pos: "bg-cabina-pos/10 text-cabina-pos",
  neg: "bg-cabina-neg/10 text-cabina-neg",
  y: "bg-cabina-y-soft text-cabina-y-ink",
  warn: "bg-cabina-warn/10 text-cabina-warn",
  info: "bg-cabina-info/10 text-cabina-info",
  n: "bg-cabina-s3 text-cabina-t2",
};

const BAR: Record<BadgeTone, string> = {
  pos: "bg-cabina-pos",
  neg: "bg-cabina-neg",
  y: "bg-cabina-y",
  warn: "bg-cabina-warn",
  info: "bg-cabina-info",
  n: "bg-cabina-t3",
};

const GROWTH_TEXT: Record<BadgeTone, string> = {
  pos: "font-semibold text-cabina-pos",
  neg: "font-semibold text-cabina-neg",
  y: "font-semibold text-cabina-y-ink",
  warn: "font-semibold text-cabina-warn",
  info: "font-semibold text-cabina-info",
  n: "text-cabina-t2",
};

function DetailLines({
  lines,
  statusLabel,
  tone,
  growthStatus,
}: {
  lines: string[];
  statusLabel?: string;
  tone?: BadgeTone;
  growthStatus?: string | null;
}) {
  const growthParts = lines.filter((line) => /Avg\. growth:/.test(line));
  const inlineParts = lines.filter((line) => !/Avg\. growth:/.test(line));
  const showBadge = Boolean(statusLabel && tone && tone !== "n");
  return (
    <div className="mt-2">
      {showBadge || inlineParts.length > 0 ? (
        <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[12px] text-cabina-t2">
          {showBadge && statusLabel && tone ? <StatusBadge label={statusLabel} tone={tone} /> : null}
          {inlineParts.map((part) => (
            <span key={part}>{part}</span>
          ))}
        </p>
      ) : null}
      {growthParts.map((part) => {
        const lineTone = cardGrowthTone(growthStatus);
        return (
          <p key={part} className={`mt-1 text-[12px] ${lineTone ? GROWTH_TEXT[lineTone] : "text-cabina-t2"}`}>
            {part}
          </p>
        );
      })}
    </div>
  );
}

export function CardRow({ children }: { children: ReactNode }) {
  const items = Children.toArray(children).filter(Boolean);
  return (
    <div className="mb-3 overflow-x-auto">
      <div
        className="grid w-full gap-2"
        style={{ gridTemplateColumns: `repeat(${Math.max(items.length, 1)}, minmax(11rem, 1fr))` }}
      >
        {items}
      </div>
    </div>
  );
}

type MetricCardProps = {
  title: string;
  value: string;
  fullValue?: string;
  icon: LucideIcon;
  tone?: BadgeTone;
  statusLabel?: string;
  lines?: string[];
  growthStatus?: string | null;
};

export function MetricCard({
  title,
  value,
  fullValue,
  icon: Icon,
  tone,
  statusLabel,
  lines = [],
  growthStatus,
}: MetricCardProps) {
  const progress = cardProgressPct(title, value, lines);
  const edge = tone ? EDGE[tone] : "border-l-cabina-b1";
  return (
    <article
      className={`flex h-full w-full min-w-0 flex-col rounded-xl border border-cabina-b1 border-l-4 bg-cabina-s1 p-[14px_16px_12px] shadow-card ${edge}`}
      title={fullValue}
    >
      <div className="flex items-center justify-between gap-3">
        <p className="min-w-0 truncate text-[12.5px] font-medium text-cabina-t2">{title}</p>
        <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${tone ? CHIP[tone] : "bg-cabina-s3 text-cabina-t1"}`}>
          <Icon className="h-[15px] w-[15px]" strokeWidth={1.9} aria-hidden />
        </span>
      </div>
      <p className={`mt-2 font-semibold leading-none tracking-[-0.03em] text-cabina-t1 tabular-nums ${lines.length > 0 ? "text-[22px]" : "text-[28px]"}`}>
        {value}
      </p>
      {lines.length > 0 ? (
        <DetailLines lines={lines} statusLabel={statusLabel} tone={tone} growthStatus={growthStatus} />
      ) : (
        <p className="mt-2 text-[11.5px] text-cabina-t2">{fullValue && fullValue !== value ? fullValue : " "}</p>
      )}
      {progress != null ? (
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-cabina-s3" aria-hidden>
          <div className={`h-full rounded-full ${tone ? BAR[tone] : "bg-cabina-t3"}`} style={{ width: `${progress}%` }} />
        </div>
      ) : null}
    </article>
  );
}
