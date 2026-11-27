"use client";

import { forwardRef, memo, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import type { EChartsOption } from "echarts";
import type EChartsReact from "echarts-for-react/lib/core";
import { chartMotion, echarts, ensureQctTheme, QCT_LEDGER_CHART_THEME } from "./echartsCore";

export type ChartExportHandle = {
  exportPng: (filename?: string) => void;
};

type EChartProps = {
  option: EChartsOption;
  height?: number | string;
  className?: string;
  dataPointCount?: number;
};

function countDataPoints(option: EChartsOption): number {
  const series = option.series;
  if (!series) return 0;
  const list = Array.isArray(series) ? series : [series];
  let max = 0;
  for (const s of list) {
    const data = (s as { data?: unknown[] }).data;
    if (Array.isArray(data)) max = Math.max(max, data.length);
  }
  const xAxis = option.xAxis;
  const xList = Array.isArray(xAxis) ? xAxis : xAxis ? [xAxis] : [];
  for (const ax of xList) {
    const data = (ax as { data?: unknown[] }).data;
    if (Array.isArray(data)) max = Math.max(max, data.length);
  }
  return max;
}

function downloadDataUrl(dataUrl: string, filename: string) {
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = filename.endsWith(".png") ? filename : `${filename}.png`;
  link.click();
}

const EChartInner = forwardRef<ChartExportHandle, EChartProps>(function EChartInner(
  { option, height = 320, className, dataPointCount = 0 },
  ref,
) {
  const chartRef = useRef<EChartsReact | null>(null);

  useEffect(() => {
    ensureQctTheme();
  }, []);

  const points = dataPointCount || countDataPoints(option);

  const memoOption = useMemo(
    () => ({
      ...option,
      ...chartMotion(points),
    }),
    [option, points],
  );

  useImperativeHandle(ref, () => ({
    exportPng(filename = "chart") {
      const inst = chartRef.current?.getEchartsInstance();
      if (!inst) return;
      const dataUrl = inst.getDataURL({
        type: "png",
        pixelRatio: 2,
        backgroundColor: "#FFFFFF",
      });
      downloadDataUrl(dataUrl, filename);
    },
  }));

  return (
    <ReactEChartsCore
      ref={chartRef}
      echarts={echarts}
      option={memoOption}
      theme={QCT_LEDGER_CHART_THEME}
      style={{ height, width: "100%" }}
      className={className}
      notMerge={false}
      lazyUpdate
      opts={{ renderer: "canvas" }}
      replaceMerge={["series"]}
    />
  );
});

export default memo(EChartInner);
