import type { EChartsOption } from "echarts";
import { LEDGER_COLORS, axisStyle, legendStyle, tooltipStyle } from "@/components/kpi/charts/theme";

export const CHART_PANEL_BG = LEDGER_COLORS.surface;

export type OverviewSeriesDataset = {
  categories: string[];
  series: Array<{ status: string; data: number[] }>;
};

function columnTotal(dataset: OverviewSeriesDataset, index: number): number {
  return dataset.series.reduce((sum, item) => sum + (item.data[index] ?? 0), 0);
}

function outsideValueLabel(formatter: (params: { dataIndex?: number; value?: unknown }) => string) {
  return {
    show: true,
    position: "top" as const,
    distance: 4,
    fontSize: 10.5,
    fontWeight: 600,
    color: LEDGER_COLORS.labelOutside,
    formatter,
  };
}

export function buildStackedBlockBarOption(
  dataset: OverviewSeriesDataset,
  resolveSeriesLabel: (key: string) => string,
  resolveSeriesColor: (key: string) => string,
  emptyLabel: string,
  axisName: string,
  axisLabelRotate: number,
  stacked = true,
): EChartsOption {
  const hasData = dataset.series.some((item) => item.data.some((value) => value > 0));
  const axis = axisStyle();
  const lastIndex = dataset.series.length - 1;

  return {
    tooltip: {
      ...tooltipStyle(),
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    legend: {
      ...legendStyle(),
      top: undefined,
      bottom: 0,
      type: "scroll",
      icon: "rect",
      itemWidth: 10,
      itemHeight: 10,
      selectedMode: true,
      data: dataset.series.map((item) => resolveSeriesLabel(item.status)),
    },
    grid: {
      left: 12,
      right: 12,
      top: 28,
      bottom: 40,
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: dataset.categories,
      ...axis,
      axisLabel: {
        ...axis.axisLabel,
        fontSize: 10,
        rotate: axisLabelRotate,
      },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: axisName,
      nameTextStyle: { color: LEDGER_COLORS.ink3, fontSize: 11 },
      ...axis,
    },
    series: dataset.series.map((item, seriesIndex) => ({
      name: resolveSeriesLabel(item.status),
      type: "bar" as const,
      ...(stacked ? { stack: "total" } : {}),
      barMaxWidth: 36,
      emphasis: { focus: "series" as const },
      itemStyle: {
        borderRadius: 0,
        borderColor: LEDGER_COLORS.surface,
        borderWidth: 1,
        color: resolveSeriesColor(item.status),
      },
      label: stacked
        ? seriesIndex === lastIndex
          ? outsideValueLabel((params) => {
              const total = columnTotal(dataset, params.dataIndex ?? 0);
              return total > 0 ? String(total) : "";
            })
          : { show: false }
        : outsideValueLabel((params) => {
            const raw = params.value;
            const value = typeof raw === "number" ? raw : 0;
            return value > 0 ? String(value) : "";
          }),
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
  const axis = axisStyle();
  const hourInterval = dataset.categories.length <= 24 ? 0 : 1;

  return {
    tooltip: {
      ...tooltipStyle(),
      trigger: "item",
      formatter: (params: unknown) => {
        const p = params as { seriesName?: string; value?: [string, number, number] | null };
        const value = p.value;
        if (!value) return "";
        return `${p.seriesName ?? ""}<br/>${value[0]}: ${value[1]} ${axisName.toLowerCase()}`;
      },
    },
    legend: {
      ...legendStyle(),
      top: undefined,
      bottom: 0,
      type: "scroll",
      icon: "circle",
      itemWidth: 10,
      itemHeight: 10,
      selectedMode: true,
      data: dataset.series.map((item) => resolveSeriesLabel(item.status)),
    },
    grid: {
      left: 12,
      right: 12,
      top: 28,
      bottom: 40,
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: dataset.categories,
      ...axis,
      axisLabel: { ...axis.axisLabel, fontSize: 10, interval: hourInterval },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: axisName,
      nameTextStyle: { color: LEDGER_COLORS.ink3, fontSize: 11 },
      ...axis,
    },
    series: dataset.series.map((item) => ({
      name: resolveSeriesLabel(item.status),
      type: "scatter" as const,
      data: item.data
        .map((count, index) =>
          count > 0 ? [dataset.categories[index], count, count] : null,
        )
        .filter((point): point is [string, number, number] => point !== null),
      symbolSize: (value: [string, number, number]) =>
        Math.max(10, Math.min(34, 8 + value[2] * 2.1)),
      itemStyle: {
        opacity: 0.88,
        borderColor: LEDGER_COLORS.surface,
        borderWidth: 1.2,
        color: resolveSeriesColor(item.status),
      },
      emphasis: {
        scale: 1.15,
        focus: "series" as const,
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
