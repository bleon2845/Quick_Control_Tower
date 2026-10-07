import type { EChartsOption } from "echarts";
import { LEDGER_COLORS } from "@/components/kpi/charts/theme";

export const CHART_PANEL_BG = LEDGER_COLORS.surface;

export type OverviewSeriesDataset = {
  categories: string[];
  series: Array<{ status: string; data: number[] }>;
};

export function buildStackedBlockBarOption(
  dataset: OverviewSeriesDataset,
  resolveSeriesLabel: (key: string) => string,
  resolveSeriesColor: (key: string) => string,
  emptyLabel: string,
  axisName: string,
  axisLabelRotate: number,
): EChartsOption {
  const hasData = dataset.series.some((item) => item.data.some((value) => value > 0));

  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    legend: {
      top: 0,
      type: "scroll",
      selectedMode: true,
      data: dataset.series.map((item) => resolveSeriesLabel(item.status)),
    },
    grid: {
      left: 12,
      right: 12,
      top: 48,
      bottom: 8,
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: dataset.categories,
      axisLabel: {
        fontSize: 10,
        rotate: axisLabelRotate,
      },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: axisName,
    },
    series: dataset.series.map((item) => ({
      name: resolveSeriesLabel(item.status),
      type: "bar",
      stack: "total",
      barMaxWidth: 52,
      emphasis: { focus: "series" },
      itemStyle: {
        borderRadius: 10,
        borderColor: CHART_PANEL_BG,
        borderWidth: 4,
        color: resolveSeriesColor(item.status),
      },
      data: item.data,
    })),
    ...(hasData
      ? {}
      : {
          graphic: {
            type: "text",
            left: "center",
            top: "middle",
            style: {
              text: emptyLabel,
              fill: LEDGER_COLORS.ink3,
              fontSize: 13,
            },
          },
        }),
  };
}

export function buildBubbleOption(
  dataset: OverviewSeriesDataset,
  resolveSeriesLabel: (key: string) => string,
  resolveSeriesColor: (key: string) => string,
  emptyLabel: string,
  axisName: string,
): EChartsOption {
  const hasData = dataset.series.some((item) => item.data.some((value) => value > 0));

  return {
    tooltip: {
      trigger: "item",
      formatter: (params: unknown) => {
        const p = params as { seriesName?: string; value?: [string, number, number] | null };
        const value = p.value;
        if (!value) return "";
        return `${p.seriesName ?? ""}<br/>${value[0]}: ${value[1]} ${axisName.toLowerCase()}`;
      },
    },
    legend: {
      top: 0,
      type: "scroll",
      selectedMode: true,
      data: dataset.series.map((item) => resolveSeriesLabel(item.status)),
    },
    grid: {
      left: 12,
      right: 12,
      top: 48,
      bottom: 8,
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: dataset.categories,
      axisLabel: { fontSize: 10, interval: 1 },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: axisName,
    },
    series: dataset.series.map((item) => ({
      name: resolveSeriesLabel(item.status),
      type: "scatter",
      data: item.data
        .map((count, index) =>
          count > 0 ? [dataset.categories[index], count, count] : null,
        )
        .filter((point): point is [string, number, number] => point !== null),
      symbolSize: (value: [string, number, number]) =>
        Math.max(14, Math.min(56, 12 + value[2] * 8)),
      itemStyle: {
        opacity: 0.9,
        color: resolveSeriesColor(item.status),
      },
      emphasis: {
        scale: 1.15,
        focus: "series",
      },
    })),
    ...(hasData
      ? {}
      : {
          graphic: {
            type: "text",
            left: "center",
            top: "middle",
            style: {
              text: emptyLabel,
              fill: LEDGER_COLORS.ink3,
              fontSize: 13,
            },
          },
        }),
  };
}
