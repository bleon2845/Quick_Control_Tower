"use client";

import { forwardRef, useEffect, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import EChart, { type ChartExportHandle } from "@/components/kpi/charts/EChart";
import ChartSkeleton, { type ChartSkeletonVariant } from "@/components/kpi/charts/ChartSkeleton";

type LazyEChartProps = {
  option: EChartsOption;
  height?: number | string;
  className?: string;
  rootMargin?: string;
  dataPointCount?: number;
  skeletonVariant?: ChartSkeletonVariant;
  theme?: "qct" | "qct-ledger";
};

const LazyEChart = forwardRef<ChartExportHandle, LazyEChartProps>(function LazyEChart(
  {
    option,
    height = 320,
    className,
    rootMargin = "200px 0px",
    dataPointCount,
    skeletonVariant = "bar",
    theme,
  },
  ref,
) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const observer = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting),
      { rootMargin, threshold: 0.01 },
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [rootMargin]);

  const heightValue = typeof height === "number" ? `${height}px` : height;
  const fillParent = typeof height === "string";

  return (
    <div
      ref={containerRef}
      className={fillParent ? "h-full min-h-0 w-full" : undefined}
      style={fillParent ? { height: "100%", width: "100%" } : { minHeight: heightValue, width: "100%" }}
    >
      {visible ? (
        <EChart
          ref={ref}
          option={option}
          height={height}
          className={className}
          dataPointCount={dataPointCount}
          theme={theme}
        />
      ) : (
        <ChartSkeleton height={heightValue} variant={skeletonVariant} />
      )}
    </div>
  );
});

export default LazyEChart;
