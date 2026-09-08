"use client";

import type { CommercialDealsCreatedChart } from "@/types/commercial";
import {
  QCT_COLORS,
  ECHART_BASE,
  axisStyle,
  tooltipStyle,
  legendStyle,
} from "@/components/kpi/charts/theme";
import { chartMotion } from "@/components/kpi/charts/echartsCore";

/**
 * Deals Created combo: overlay bar (total deals) + lines per owner.
 * Title lives only in `ChartCard` — no internal ECharts title.
 */
export function dealsCreatedComboOption(
  chart: CommercialDealsCreatedChart,
  _title: string,
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const axis = axisStyle();
  const motion = chartMotion(chart.periods.length);

  const series: Record<string, unknown>[] = [
    {
      name: "Total Deals",
      type: "bar",
      data: chart.totalDeals,
      itemStyle: { color: "rgba(253, 212, 2, 0.5)" },
      barGap: "-100%",
      barWidth: "52%",
      z: 1,
      label: {
        show: chart.periods.length <= 24,
        position: "insideBottom",
        verticalAlign: "bottom",
        color: "#111111",
        fontSize: 10,
        fontFamily: "Inter",
      },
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
    ...ECHART_BASE,
    ...motion,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: {
      ...legendStyle(),
      type: "scroll",
      top: 0,
      textStyle: { color: QCT_COLORS.textLight },
    },
    grid: { left: 48, right: 24, top: 40, bottom: 48, containLabel: true },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axis,
      axisLabel: { color: QCT_COLORS.text, rotate: chart.periods.length > 12 ? 45 : 0 },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: "Count",
      nameTextStyle: { color: QCT_COLORS.gray },
      axisLabel: { color: QCT_COLORS.text },
      splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
    },
    series,
  };
}

/** Barras agrupadas: deals por probabilidad (50/75/90) y fecha. */
export function prospectingProbabilityBarOption(
  chart: { periods: string[]; series: { name: string; data: number[]; color: string }[] },
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const axis = axisStyle();
  const motion = chartMotion(chart.periods.length);
  const pointCount = chart.periods.length * Math.max(1, chart.series.length);

  return {
    ...ECHART_BASE,
    ...chartMotion(pointCount),
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: {
      ...legendStyle(),
      bottom: 0,
      textStyle: { color: QCT_COLORS.text },
    },
    grid: { left: 48, right: 24, top: 32, bottom: 56, containLabel: true },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axis,
      axisLabel: { color: QCT_COLORS.text, rotate: chart.periods.length > 12 ? 45 : 0 },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: "Deals",
      nameTextStyle: { color: QCT_COLORS.gray },
      axisLabel: { color: QCT_COLORS.text },
      splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
    },
    series: chart.series.map((s) => ({
      name: s.name,
      type: "bar",
      data: s.data,
      barMaxWidth: 28,
      itemStyle: { color: s.color },
      label: {
        show: chart.periods.length <= 24,
        position: "top",
        color: "#ccc",
        fontSize: 10,
        fontFamily: "Inter",
      },
      ...motion,
    })),
  };
}
