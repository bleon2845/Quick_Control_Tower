"use client";

import type { ReactNode } from "react";
import type { EChartsOption } from "echarts";
import { PanelCard } from "@/shared/ui/panel-card";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";
import { CabinaChart } from "@/features/finance/components/CabinaChart";

export type ChartLegendItem = {
  label: string;
  swatch?: string;
  color?: string;
};

type ChartPanelProps = {
  title: string;
  subtitle?: string;
  legend?: ChartLegendItem[];
  extra?: ReactNode;
  option: EChartsOption | null;
  height?: number;
  state: "loading" | "empty" | "error" | "ready";
  emptyTitle: string;
  emptyDetail: string;
  errorTitle?: string;
  errorDetail?: string;
  retryLabel?: string;
  onRetry?: () => void;
  description: string;
};

export function ChartPanel({
  title,
  subtitle,
  legend = [],
  extra,
  option,
  height = 380,
  state,
  emptyTitle,
  emptyDetail,
  errorTitle = "",
  errorDetail = "",
  retryLabel = "",
  onRetry,
  description,
}: ChartPanelProps) {
  return (
    <PanelCard
      title={title}
      aside={
        <span className="flex flex-wrap items-center justify-end gap-3">
          {legend.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5">
              <span
                className={`h-2 w-3 rounded-sm ${item.swatch ?? ""}`}
                style={item.color ? { backgroundColor: item.color } : undefined}
                aria-hidden
              />
              {item.label}
            </span>
          ))}
          {extra}
        </span>
      }
    >
      {subtitle ? <p className="px-4 pt-3 text-[12px] text-cabina-t2">{subtitle}</p> : null}
      <p className="sr-only">{description}</p>
      {state === "loading" ? <BlockSkeleton /> : null}
      {state === "empty" ? <EmptyState title={emptyTitle} detail={emptyDetail} /> : null}
      {state === "error" && onRetry ? (
        <ErrorState title={errorTitle} detail={errorDetail} retryLabel={retryLabel} onRetry={onRetry} />
      ) : null}
      {state === "ready" && option ? <CabinaChart option={option} height={height} label={description} /> : null}
    </PanelCard>
  );
}
