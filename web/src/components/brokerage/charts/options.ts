import type { EChartsOption } from "echarts";
import type { BrokerageCharts, BrokerageMode } from "@/types/brokerage";
import {
  ECHART_BASE,
  QCT_COLORS,
  axisStyle,
  legendStyle,
  tooltipStyle,
} from "@/components/kpi/charts/theme";

/** Corporate palette (graphs-ui §5) — LTL yellow, FTL dark gold. */
const LTL = QCT_COLORS.yellow;
const FTL = "#473B01";
const REP_PALETTE = [
  QCT_COLORS.yellow,
  QCT_COLORS.green,
  QCT_COLORS.yellowLight,
  QCT_COLORS.brown,
  QCT_COLORS.gray,
  "#FFFFFF",
  "#EF4444",
] as const;

export type UsMapMetric = "count" | "revenue" | "profit";

function moneyAxis(value: number): string {
  if (Math.abs(value) >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `$${(value / 1_000).toFixed(0)}k`;
  return `$${value.toFixed(0)}`;
}

function moneyLabel(value: unknown): string {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n)) return "";
  return moneyAxis(n);
}

/**
 * Monthly Services QTY — graphs-ui §6.2 combo + §6.3 grouped bars.
 * Corporate yellow / yellowLight bars + green Revenue line.
 */
export function monthlyServicesOption(
  charts: BrokerageCharts["monthlyServices"],
  mode: BrokerageMode = "ALL",
): EChartsOption {
  const showBarLabels = charts.labels.length <= 18;
  const totalRevenue = charts.labels.map((_, i) => (charts.ltlUsd[i] ?? 0) + (charts.ftlUsd[i] ?? 0));
  const revenue =
    mode === "LTL" ? charts.ltlUsd : mode === "FTL" ? charts.ftlUsd : totalRevenue;

  const barSeries: EChartsOption["series"] = [];
  if (mode === "ALL" || mode === "LTL") {
    barSeries.push({
      name: "LTL",
      type: "bar",
      data: charts.ltlCounts,
      itemStyle: { color: LTL },
      barMaxWidth: 36,
      barGap: "30%",
      yAxisIndex: 0,
      label: {
        show: showBarLabels,
        position: "insideBottom",
        verticalAlign: "bottom",
        fontSize: 10,
        fontFamily: "Inter, system-ui, sans-serif",
        color: "#111111",
        formatter: "{c}",
      },
    });
  }
  if (mode === "ALL" || mode === "FTL") {
    barSeries.push({
      name: "FTL",
      type: "bar",
      data: charts.ftlCounts,
      itemStyle: { color: FTL },
      barMaxWidth: 36,
      yAxisIndex: 0,
      label: {
        show: showBarLabels,
        position: "insideBottom",
        verticalAlign: "bottom",
        fontSize: 10,
        fontFamily: "Inter, system-ui, sans-serif",
        color: "#FFFFFF",
        formatter: "{c}",
      },
    });
  }

  const legendData =
    mode === "ALL" ? ["LTL", "FTL", "Revenue"] : mode === "LTL" ? ["LTL", "Revenue"] : ["FTL", "Revenue"];

  return {
    ...ECHART_BASE,
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "cross" },
      ...tooltipStyle(),
    },
    legend: {
      ...legendStyle(),
      top: undefined,
      bottom: 0,
      type: "scroll",
      data: legendData,
    },
    grid: { ...ECHART_BASE.grid, right: 56, bottom: 56, top: 40 },
    xAxis: {
      type: "category",
      data: charts.labels,
      ...axisStyle(),
      axisTick: { alignWithLabel: true },
    },
    yAxis: [
      { type: "value", name: "QTY", minInterval: 1, ...axisStyle() },
      {
        type: "value",
        name: "Revenue",
        ...axisStyle(),
        axisLabel: { ...axisStyle().axisLabel, formatter: moneyAxis },
      },
    ],
    series: [
      ...barSeries,
      {
        name: "Revenue",
        type: "line",
        data: revenue,
        yAxisIndex: 1,
        itemStyle: {
          color: QCT_COLORS.green,
          borderColor: QCT_COLORS.green,
          borderWidth: 2,
        },
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        label: {
          show: charts.labels.length <= 18,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => moneyLabel(p.value),
          fontSize: 11,
          color: QCT_COLORS.textLight,
        },
      },
    ],
  };
}

/** US states map — Services / Revenue / Profit (graphs-ui visualMap heatmap colors). */
export function usStateMapOption(
  chart: NonNullable<BrokerageCharts["usStateMap"]>,
  metric: UsMapMetric = "count",
): EChartsOption {
  const rows = chart.states ?? [];
  const valueOf = (r: (typeof rows)[number]) =>
    metric === "revenue" ? r.revenue : metric === "profit" ? r.profit : r.count;
  const data = rows.map((r) => ({
    name: r.state,
    value: valueOf(r),
    count: r.count,
    revenue: r.revenue,
    profit: r.profit,
    code: r.code,
  }));
  const maxVal = Math.max(...data.map((d) => d.value), 1);
  const metricLabel =
    metric === "revenue" ? "Revenue" : metric === "profit" ? "Profit" : "Services";

  return {
    ...ECHART_BASE,
    tooltip: {
      trigger: "item",
      ...tooltipStyle(),
      formatter: (params: unknown) => {
        const p = params as {
          name?: string;
          data?: { count?: number; revenue?: number; profit?: number; code?: string };
        };
        const d = p.data;
        if (!d) return p.name ?? "";
        const code = d.code ? ` (${d.code})` : "";
        return [
          `<strong>${p.name ?? ""}${code}</strong>`,
          `Services: ${(d.count ?? 0).toLocaleString("en-US")}`,
          `Revenue: ${moneyAxis(d.revenue ?? 0)}`,
          `Profit: ${moneyAxis(d.profit ?? 0)}`,
        ].join("<br/>");
      },
    },
    visualMap: {
      min: 0,
      max: maxVal,
      left: 8,
      bottom: 8,
      text: [metricLabel, ""],
      calculable: false,
      itemWidth: 14,
      itemHeight: 120,
      textStyle: { color: "#ccc", fontSize: 10 },
      inRange: {
        color: ["#CF2417", "#FFEB3B", "#0FD614"],
      },
    },
    series: [
      {
        name: metricLabel,
        type: "map",
        map: "USA",
        roam: true,
        scaleLimit: { min: 0.8, max: 4 },
        emphasis: {
          label: { show: true, color: "#111111" },
          itemStyle: { areaColor: QCT_COLORS.yellow },
        },
        itemStyle: {
          borderColor: QCT_COLORS.dark,
          borderWidth: 0.6,
          areaColor: "rgba(255,255,255,0.06)",
        },
        data,
      },
    ],
  };
}

/** Multi-line sales rep trend — graphs-ui §6.6. */
export function repTrendOption(charts: BrokerageCharts["repTrend"]): EChartsOption {
  return {
    ...ECHART_BASE,
    tooltip: {
      trigger: "axis",
      ...tooltipStyle(),
      valueFormatter: (v) => moneyAxis(Number(v)),
    },
    legend: { ...legendStyle(), type: "scroll", top: undefined, bottom: 0 },
    grid: { ...ECHART_BASE.grid, top: 32, bottom: 56 },
    xAxis: {
      type: "category",
      data: charts.labels,
      ...axisStyle(),
    },
    yAxis: {
      type: "value",
      name: "USD",
      ...axisStyle(),
      axisLabel: { ...axisStyle().axisLabel, formatter: moneyAxis },
    },
    series: charts.series.map((s, idx) => {
      const color = REP_PALETTE[idx % REP_PALETTE.length];
      return {
        name: s.name,
        type: "line" as const,
        smooth: true,
        showSymbol: charts.months.length <= 8,
        symbolSize: 6,
        data: s.values,
        lineStyle: { width: 2, color },
        itemStyle: { color },
      };
    }),
  };
}

/** New clients per month — bar yellow — graphs-ui §6.1. */
export function newClientsOption(charts: BrokerageCharts["newClientsByMonth"]): EChartsOption {
  const showLabels = charts.labels.length <= 31;
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    grid: { ...ECHART_BASE.grid, top: 32, right: 16 },
    xAxis: {
      type: "category",
      data: charts.labels,
      ...axisStyle(),
    },
    yAxis: {
      type: "value",
      name: "Count",
      minInterval: 1,
      ...axisStyle(),
    },
    series: [
      {
        type: "bar",
        name: "New clients",
        data: charts.counts,
        itemStyle: { color: QCT_COLORS.yellow },
        barMaxWidth: 36,
        label: {
          show: showLabels,
          position: "insideBottom",
          verticalAlign: "bottom",
          fontSize: 10,
          color: "#111111",
          formatter: "{c}",
        },
      },
    ],
  };
}

/** Cumulative billing area — graphs-ui §6.6. */
export function clientCumulativeOption(
  points: Array<{ month: string; usd: number }>,
): EChartsOption {
  return {
    ...ECHART_BASE,
    tooltip: {
      trigger: "axis",
      ...tooltipStyle(),
      valueFormatter: (v) => moneyAxis(Number(v)),
    },
    grid: { ...ECHART_BASE.grid, top: 32, right: 16 },
    xAxis: {
      type: "category",
      data: points.map((p) => p.month),
      ...axisStyle(),
    },
    yAxis: {
      type: "value",
      name: "USD",
      ...axisStyle(),
      axisLabel: { ...axisStyle().axisLabel, formatter: moneyAxis },
    },
    series: [
      {
        type: "line",
        name: "Cumulative USD",
        smooth: true,
        areaStyle: { color: "rgba(253,212,2,0.12)" },
        lineStyle: { color: QCT_COLORS.yellow, width: 2 },
        itemStyle: { color: QCT_COLORS.yellow },
        showSymbol: points.length <= 8,
        symbolSize: 6,
        data: points.map((p) => p.usd),
      },
    ],
  };
}
