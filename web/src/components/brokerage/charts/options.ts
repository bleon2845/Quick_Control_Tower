import type { EChartsOption } from "echarts";
import type { BrokerageCharts } from "@/types/brokerage";

const LTL = "#2F6FED";
const FTL = "#FF8A3D";
const YELLOW = "#FDD402";
const GRID = "rgba(255,255,255,0.06)";
const AXIS = "#888888";

function moneyAxis(value: number): string {
  if (Math.abs(value) >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `$${(value / 1_000).toFixed(0)}k`;
  return `$${value.toFixed(0)}`;
}

export function monthlyServicesOption(charts: BrokerageCharts["monthlyServices"]): EChartsOption {
  return {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    legend: {
      top: 0,
      right: 0,
      textStyle: { color: AXIS },
    },
    grid: { left: 48, right: 16, top: 40, bottom: 32 },
    xAxis: {
      type: "category",
      data: charts.labels,
      axisLabel: { color: AXIS },
      axisLine: { lineStyle: { color: GRID } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: AXIS },
      splitLine: { lineStyle: { color: GRID } },
    },
    series: [
      {
        name: "LTL",
        type: "bar",
        data: charts.ltlCounts,
        itemStyle: { color: LTL, borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 28,
      },
      {
        name: "FTL",
        type: "bar",
        data: charts.ftlCounts,
        itemStyle: { color: FTL, borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 28,
      },
    ],
  };
}

export function repTrendOption(charts: BrokerageCharts["repTrend"]): EChartsOption {
  const palette = [YELLOW, LTL, FTL, "#00C2A8", "#A78BFA", "#F472B6", "#34D399"];
  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    legend: {
      type: "scroll",
      top: 0,
      textStyle: { color: AXIS },
    },
    grid: { left: 56, right: 16, top: 48, bottom: 32 },
    xAxis: {
      type: "category",
      data: charts.labels,
      axisLabel: { color: AXIS },
      axisLine: { lineStyle: { color: GRID } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: AXIS, formatter: moneyAxis },
      splitLine: { lineStyle: { color: GRID } },
    },
    series: charts.series.map((s, idx) => ({
      name: s.name,
      type: "line",
      smooth: true,
      showSymbol: charts.months.length <= 8,
      data: s.values,
      lineStyle: { width: 2, color: palette[idx % palette.length] },
      itemStyle: { color: palette[idx % palette.length] },
    })),
  };
}

export function newClientsOption(charts: BrokerageCharts["newClientsByMonth"]): EChartsOption {
  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 16, top: 24, bottom: 32 },
    xAxis: {
      type: "category",
      data: charts.labels,
      axisLabel: { color: AXIS },
      axisLine: { lineStyle: { color: GRID } },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLabel: { color: AXIS },
      splitLine: { lineStyle: { color: GRID } },
    },
    series: [
      {
        type: "bar",
        data: charts.counts,
        itemStyle: { color: YELLOW, borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 36,
      },
    ],
  };
}

export function clientCumulativeOption(
  points: Array<{ month: string; usd: number }>,
): EChartsOption {
  return {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      valueFormatter: (v) => moneyAxis(Number(v)),
    },
    grid: { left: 56, right: 16, top: 24, bottom: 32 },
    xAxis: {
      type: "category",
      data: points.map((p) => p.month),
      axisLabel: { color: AXIS },
      axisLine: { lineStyle: { color: GRID } },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: AXIS, formatter: moneyAxis },
      splitLine: { lineStyle: { color: GRID } },
    },
    series: [
      {
        type: "line",
        smooth: true,
        areaStyle: { color: "rgba(253,212,2,0.12)" },
        lineStyle: { color: YELLOW, width: 2 },
        itemStyle: { color: YELLOW },
        data: points.map((p) => p.usd),
      },
    ],
  };
}
