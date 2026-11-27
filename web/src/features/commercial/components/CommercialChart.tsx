"use client";

import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import type { EChartsOption } from "echarts";
import { Download } from "lucide-react";
import { echarts } from "@/features/commercial/charts/register";

type LegendItem = { label: string; color: string };

type CommercialChartPanelProps = {
  title: string;
  subtitle?: string;
  extra?: ReactNode;
  preface?: ReactNode;
  option: EChartsOption | null;
  height: number;
  exportFilename?: string;
  emptyMessage: string;
  label: string;
};

export function CommercialChartPanel({
  title,
  subtitle,
  extra,
  preface,
  option,
  height,
  exportFilename,
  emptyMessage,
  label,
}: CommercialChartPanelProps) {
  const chartRef = useRef<ReactEChartsCore>(null);
  const presented = option ? present(option) : null;

  const exportPng = () => {
    const instance = chartRef.current?.getEchartsInstance();
    if (!instance || !exportFilename) return;
    const url = instance.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: "#ffffff" });
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${exportFilename}.png`;
    anchor.click();
  };

  return (
    <section className="overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-cabina-b1 px-4 py-3">
        <div className="min-w-0">
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">{title}</h3>
          {subtitle ? <p className="mt-0.5 text-[12px] text-cabina-t2">{subtitle}</p> : null}
        </div>
        <div className="flex flex-wrap items-center justify-end gap-3">
          {presented?.legend.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5 text-[11.5px] text-cabina-t3">
              <span className="h-2 w-3 rounded-sm" style={{ backgroundColor: item.color }} aria-hidden />
              {item.label}
            </span>
          ))}
          {extra}
          {exportFilename && presented ? (
            <button
              type="button"
              onClick={exportPng}
              className="inline-flex h-8 items-center gap-1 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[12px] font-medium text-cabina-t1"
            >
              <Download className="h-3.5 w-3.5" aria-hidden />
              PNG
            </button>
          ) : null}
        </div>
      </header>
      <div className="p-3">
        {preface}
        {presented ? (
          <ChartCanvas chartRef={chartRef} option={presented.option} height={height} label={label} />
        ) : (
          <p className="py-8 text-center text-[13px] text-cabina-t2">{emptyMessage}</p>
        )}
      </div>
    </section>
  );
}

function ChartCanvas({
  chartRef,
  option,
  height,
  label,
}: {
  chartRef: RefObject<ReactEChartsCore | null>;
  option: EChartsOption;
  height: number;
  label: string;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { rootMargin: "200px 0px" });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={containerRef} style={{ minHeight: height }} role="img" aria-label={label}>
      {visible ? (
        <ReactEChartsCore ref={chartRef} echarts={echarts} option={option} notMerge style={{ height, width: "100%" }} />
      ) : null}
    </div>
  );
}

function present(option: EChartsOption): { option: EChartsOption; legend: LegendItem[] } {
  const series = (Array.isArray(option.series) ? option.series : []) as Array<{
    name?: string;
    itemStyle?: { color?: string };
    lineStyle?: { color?: string };
  }>;
  const colorFor = (name: string) => {
    const match = series.find((item) => item.name === name);
    return match?.lineStyle?.color || match?.itemStyle?.color || "#1C1B19";
  };
  const legendSource = option.legend && !Array.isArray(option.legend) ? option.legend.data : undefined;
  const fromLegend = Array.isArray(legendSource)
    ? legendSource.flatMap((entry) => {
        if (typeof entry === "string") return [{ label: entry, color: colorFor(entry) }];
        if (entry && typeof entry === "object" && "name" in entry) {
          const named = entry as { name?: string; itemStyle?: { color?: string } };
          const label = String(named.name ?? "");
          if (!label) return [];
          return [{ label, color: named.itemStyle?.color || colorFor(label) }];
        }
        return [];
      })
    : [];
  const legend = fromLegend.length
    ? fromLegend
    : series
        .filter((item) => item.name)
        .map((item) => ({
          label: String(item.name),
          color: item.lineStyle?.color || item.itemStyle?.color || "#1C1B19",
        }));
  const grid = option.grid;
  const nextGrid =
    option.visualMap != null && grid && !Array.isArray(grid)
      ? { ...grid, bottom: Math.max(Number(grid.bottom) || 0, 96) }
      : grid;
  return { option: { ...option, legend: { show: false }, grid: nextGrid }, legend };
}
