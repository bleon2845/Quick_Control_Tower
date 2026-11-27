"use client";

import { useEffect, useState } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
import { BlockSkeleton, EmptyState, ErrorState } from "@/shared/ui/state-message";

echarts.use([BarChart, LineChart, GridComponent, TooltipComponent, MarkLineComponent, CanvasRenderer]);

export type ChartSeries = {
  name: string;
  kind: "bar" | "line";
  role: "primary" | "compare" | "trend";
  data: number[];
};

type ChartCardProps = {
  title: string;
  categories: string[];
  series: ChartSeries[];
  target?: number;
  targetName?: string;
  state?: "ready" | "loading" | "empty" | "error";
  emptyTitle?: string;
  emptyDetail?: string;
  errorTitle?: string;
  errorDetail?: string;
  retryLabel?: string;
  onRetry?: () => void;
};

const ROLE_CLASS = {
  primary: "bg-cabina-chart-primary",
  compare: "bg-cabina-chart-compare",
  trend: "bg-cabina-chart-trend",
} as const;

function token(name: string, fallback: string) {
  if (typeof document === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

export function ChartCard({
  title,
  categories,
  series,
  target,
  targetName,
  state = "ready",
  emptyTitle = "",
  emptyDetail = "",
  errorTitle = "",
  errorDetail = "",
  retryLabel = "",
  onRetry,
}: ChartCardProps) {
  const [option, setOption] = useState<EChartsOption | null>(null);
  const signature = JSON.stringify({ categories, series, target, targetName });
  useEffect(() => {
    const primary = token("--chart-primary", "transparent");
    const line = token("--chart-primary-line", "transparent");
    const compare = token("--chart-compare", "transparent");
    const trend = token("--chart-trend", "transparent");
    const targetColor = token("--chart-target", "transparent");
    const grid = token("--b1", "transparent");
    const tooltipBg = token("--bar-bg", "transparent");
    const tooltipTx = token("--th-tx", "transparent");
    const label = token("--t2", "transparent");
    const colorFor = (item: ChartSeries) => (item.role === "primary" ? (item.kind === "line" ? line : primary) : item.role === "compare" ? compare : trend);
    const next: EChartsOption = {
      animation: false,
      grid: { left: 36, right: 12, top: 16, bottom: 28 },
      tooltip: { trigger: "axis", backgroundColor: tooltipBg, borderWidth: 0, textStyle: { color: tooltipTx, fontSize: 12 } },
      xAxis: { type: "category", data: categories, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false }, axisLabel: { color: label, fontSize: 11 } },
      yAxis: { type: "value", axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: true, lineStyle: { color: grid } }, axisLabel: { color: label, fontSize: 11 } },
      series: series.map((item) => ({
        name: item.name,
        type: item.kind,
        data: item.data,
        itemStyle: { color: colorFor(item) },
        lineStyle: { color: colorFor(item), width: 2 },
        symbol: "none",
        markLine:
          target != null && item.role === "primary"
            ? { symbol: "none", label: { formatter: targetName ?? "", color: targetColor }, lineStyle: { color: targetColor, type: "dashed", width: 1.4 }, data: [{ yAxis: target }] }
            : undefined,
      })),
    };
    setOption(next);
  }, [signature]);

  return (
    <section className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <header className="flex h-12 items-center justify-between gap-3 border-b border-cabina-b1 px-4">
        <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
        <ul className="flex items-center gap-3 text-[12px] text-cabina-t2">
          {series.map((item) => (
            <li key={item.name} className="inline-flex items-center gap-1.5">
              <span className={`h-2 w-2 rounded-full ${ROLE_CLASS[item.role]}`} aria-hidden />
              {item.name}
            </li>
          ))}
          {targetName ? (
            <li className="inline-flex items-center gap-1.5">
              <span className="h-0.5 w-3 border-t border-dashed border-cabina-chart-target" aria-hidden />
              {targetName}
            </li>
          ) : null}
        </ul>
      </header>
      {state === "loading" ? <BlockSkeleton /> : null}
      {state === "empty" ? <EmptyState title={emptyTitle} detail={emptyDetail} /> : null}
      {state === "error" && onRetry ? <ErrorState title={errorTitle} detail={errorDetail} retryLabel={retryLabel} onRetry={onRetry} /> : null}
      {state === "ready" && option ? <ReactEChartsCore echarts={echarts} option={option} className="h-60" notMerge lazyUpdate /> : null}
    </section>
  );
}
