"use client";

import type { CommercialDealsCreatedChart } from "@/types/commercial";
import { QCT_COLORS } from "@/components/kpi/charts/theme";

export function dealsCreatedComboOption(
  chart: CommercialDealsCreatedChart,
  title: string,
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const series: Record<string, unknown>[] = [
    {
      name: "Total Deals",
      type: "bar",
      data: chart.totalDeals,
      itemStyle: { color: "rgba(253, 212, 2, 0.5)" },
      barGap: "-100%",
      z: 1,
    },
    ...chart.series.map((s) => ({
      name: s.name,
      type: "line",
      data: s.data,
      smooth: false,
      symbol: "circle",
      symbolSize: 8,
      lineStyle: { width: 2, color: s.color },
      itemStyle: { color: s.color },
      z: 2,
    })),
  ];

  return {
    title: { text: title, left: 0, textStyle: { color: QCT_COLORS.text, fontSize: 14 } },
    tooltip: { trigger: "axis" },
    legend: {
      type: "scroll",
      top: 28,
      textStyle: { color: QCT_COLORS.textLight },
    },
    grid: { left: 48, right: 24, top: 72, bottom: 48 },
    xAxis: {
      type: "category",
      data: chart.periods,
      axisLabel: { color: QCT_COLORS.text, rotate: chart.periods.length > 12 ? 45 : 0 },
      axisLine: { lineStyle: { color: QCT_COLORS.grid } },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLabel: { color: QCT_COLORS.text },
      splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
    },
    series,
  };
}
