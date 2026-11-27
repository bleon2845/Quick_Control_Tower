"use client";

import { useEffect, useRef, useState } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import type { EChartsOption } from "echarts";
import { echarts } from "@/components/kpi/charts/echartsCore";

type CabinaChartProps = {
  option: EChartsOption;
  height: number;
  label: string;
};

export function CabinaChart({ option, height, label }: CabinaChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), {
      rootMargin: "200px 0px",
      threshold: 0.01,
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={containerRef} style={{ minHeight: height }} aria-label={label} role="img">
      {visible ? (
        <ReactEChartsCore echarts={echarts} option={option} notMerge style={{ height, width: "100%" }} />
      ) : null}
    </div>
  );
}
