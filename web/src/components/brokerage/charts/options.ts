import type { EChartsOption } from "echarts";
import type { BrokerageCharts, BrokerageMode } from "@/types/brokerage";
import { TRANSPORT_SERVICE_MODES } from "@/types/brokerage";
import {
  ECHART_BASE,
  LEDGER_COLORS,
  axisStyle,
  legendStyle,
  seriesColor,
  tooltipStyle,
} from "@/components/kpi/charts/theme";

export type UsMapMetric = "count" | "revenue" | "profit";

const DEFAULT_MONTHLY_LINES = [...TRANSPORT_SERVICE_MODES];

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

function monthlyLines(charts: BrokerageCharts["monthlyServices"]): string[] {
  if (charts.lines?.length) return charts.lines;
  return DEFAULT_MONTHLY_LINES;
}

function lineCounts(charts: BrokerageCharts["monthlyServices"], line: string): number[] {
  if (charts.countsByLine?.[line]) return charts.countsByLine[line];
  if (line === "LTL") return charts.ltlCounts;
  if (line === "FTL") return charts.ftlCounts;
  return charts.labels.map(() => 0);
}

function lineUsd(charts: BrokerageCharts["monthlyServices"], line: string): number[] {
  if (charts.usdByLine?.[line]) return charts.usdByLine[line];
  if (line === "LTL") return charts.ltlUsd;
  if (line === "FTL") return charts.ftlUsd;
  return charts.labels.map(() => 0);
}

/**
 * Monthly Services QTY — graphs-ui §6.2 combo + §6.3 grouped bars.
 * All Transport lines: Primus LTL/FTL + QuickApp Dedicated/Transfer/Drayage.
 */
export function monthlyServicesOption(
  charts: BrokerageCharts["monthlyServices"],
  mode: BrokerageMode = "ALL",
): EChartsOption {
  const showBarLabels = charts.labels.length <= 18;
  const lines = monthlyLines(charts);
  const visibleLines = mode === "ALL" ? lines : lines.filter((line) => line === mode);
  const revenue = charts.labels.map((_, i) =>
    visibleLines.reduce((sum, line) => sum + (lineUsd(charts, line)[i] ?? 0), 0),
  );

  const barSeries: EChartsOption["series"] = visibleLines.map((line, index) => ({
    name: line,
    type: "bar",
    data: lineCounts(charts, line),
    itemStyle: { color: seriesColor(index) },
    barMaxWidth: 28,
    barGap: "20%",
    yAxisIndex: 0,
    label: {
      show: showBarLabels && visibleLines.length <= 3,
      position: "insideBottom",
      verticalAlign: "bottom",
      fontSize: 10,
      fontFamily: "Inter, system-ui, sans-serif",
      color: LEDGER_COLORS.labelOnDark,
      formatter: "{c}",
    },
  }));

  const legendData = [...visibleLines, "Revenue"];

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
          color: LEDGER_COLORS.compliance,
          borderColor: LEDGER_COLORS.compliance,
          borderWidth: 2,
        },
        lineStyle: { color: LEDGER_COLORS.compliance, width: 2 },
        symbolSize: 8,
        label: {
          show: charts.labels.length <= 18,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => moneyLabel(p.value),
          fontSize: 11,
          color: LEDGER_COLORS.labelOutside,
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
      textStyle: { color: LEDGER_COLORS.ink2, fontSize: 10 },
      inRange: {
        color: [...LEDGER_COLORS.map],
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
          label: { show: true, color: LEDGER_COLORS.ink },
          itemStyle: { areaColor: LEDGER_COLORS.gold },
        },
        itemStyle: {
          borderColor: LEDGER_COLORS.surface,
          borderWidth: 0.6,
          areaColor: LEDGER_COLORS.paper,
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
      const color = seriesColor(idx);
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
        itemStyle: { color: LEDGER_COLORS.ink },
        barMaxWidth: 36,
        label: {
          show: showLabels,
          position: "insideBottom",
          verticalAlign: "bottom",
          fontSize: 10,
          color: LEDGER_COLORS.labelOnDark,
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
        areaStyle: { color: LEDGER_COLORS.gold, opacity: 0.12 },
        lineStyle: { color: LEDGER_COLORS.gold, width: 2 },
        itemStyle: { color: LEDGER_COLORS.gold },
        showSymbol: points.length <= 8,
        symbolSize: 6,
        data: points.map((p) => p.usd),
      },
    ],
  };
}

export type TransportRevenueMetric = "revenue" | "services";

function compactUsd(value: number | null | undefined): string {
  if (value == null) return "";
  if (Math.abs(value) >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `$${Math.round(value / 1_000)}K`;
  return `$${Math.round(value).toLocaleString()}`;
}

/** Least-squares trend over the closed months (a partial last month is left out). */
function linearTrend(values: number[], closedCount: number): Array<number | null> {
  const n = Math.max(0, Math.min(closedCount, values.length));
  if (n < 2) return values.map(() => null);
  const xs = Array.from({ length: n }, (_, i) => i);
  const meanX = xs.reduce((a, b) => a + b, 0) / n;
  const meanY = values.slice(0, n).reduce((a, b) => a + b, 0) / n;
  const den = xs.reduce((a, x) => a + (x - meanX) ** 2, 0);
  const slope = den ? xs.reduce((a, x, i) => a + (x - meanX) * (values[i] - meanY), 0) / den : 0;
  return values.map((_, i) => Math.round(meanY + slope * (i - meanX)));
}

/**
 * Transport "Total Invoiced By Month" in the Finances look: black bars with the amount
 * inside, the current (partial) month in neutral, dashed trend, and GP % on the right
 * axis (Primus LTL + FTL only; QuickApp has no cost).
 */
export function transportRevenueGpOption(
  monthly: {
    labels: string[];
    revenue: number[];
    services: number[];
    gpPct: Array<number | null>;
    partialLast: boolean;
  },
  metric: TransportRevenueMetric = "revenue",
): EChartsOption {
  const values = metric === "revenue" ? monthly.revenue : monthly.services;
  const lastIndex = values.length - 1;
  const closed = monthly.partialLast ? lastIndex : values.length;
  const barName = metric === "revenue" ? "Invoiced" : "Services";
  const gpName = "GP %";
  const fmt = (v: number | null | undefined) =>
    v == null ? "" : metric === "revenue" ? compactUsd(v) : Math.round(v).toLocaleString();
  const gp = monthly.gpPct.map((v) => (v == null ? null : Math.round(v * 1000) / 10));

  return {
    ...ECHART_BASE,
    tooltip: {
      ...tooltipStyle(),
      trigger: "axis",
      formatter: (params: unknown) => {
        const items = (Array.isArray(params) ? params : [params]) as Array<{
          axisValue?: string;
          marker?: string;
          seriesName?: string;
          value?: unknown;
        }>;
        if (!items.length) return "";
        const lines = items.map((p) => {
          const v = typeof p.value === "number" ? p.value : null;
          const shown = p.seriesName === gpName ? (v == null ? "—" : `${v.toFixed(1)}%`) : fmt(v);
          return `${p.marker ?? ""}${p.seriesName}: ${shown}`;
        });
        return `${items[0].axisValue ?? ""}<br/>${lines.join("<br/>")}`;
      },
    },
    legend: { ...legendStyle(), top: undefined, bottom: 0, data: [barName, "Trend", gpName] },
    grid: { ...ECHART_BASE.grid, top: 36, bottom: 48 },
    xAxis: { type: "category", data: monthly.labels, axisTick: { alignWithLabel: true }, ...axisStyle() },
    yAxis: [
      { type: "value", name: metric === "revenue" ? "USD" : "Services", ...axisStyle() },
      { type: "value", name: "%", min: 0, max: 40, ...axisStyle(), splitLine: { show: false } },
    ],
    series: [
      {
        name: barName,
        type: "bar",
        barWidth: "52%",
        itemStyle: { color: LEDGER_COLORS.ink },
        data: values.map((value, i) => ({
          value,
          itemStyle: {
            color: monthly.partialLast && i === lastIndex ? LEDGER_COLORS.neutral : LEDGER_COLORS.ink,
          },
        })),
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) => fmt(typeof p.value === "number" ? p.value : null),
          fontSize: 13,
          color: LEDGER_COLORS.labelOnDark,
        },
      },
      {
        name: "Trend",
        type: "line",
        data: linearTrend(values, closed),
        lineStyle: { color: LEDGER_COLORS.ink3, type: "dashed" },
        itemStyle: { color: LEDGER_COLORS.ink3 },
        showSymbol: true,
        symbolSize: 4,
      },
      {
        name: gpName,
        type: "line",
        yAxisIndex: 1,
        data: gp,
        connectNulls: true,
        lineStyle: { color: LEDGER_COLORS.compliance },
        itemStyle: { color: LEDGER_COLORS.compliance },
        label: {
          show: true,
          position: "top",
          formatter: (p) => (typeof p.value === "number" ? `${p.value.toFixed(1)}%` : ""),
          fontSize: 10,
          color: LEDGER_COLORS.compliance,
        },
      },
    ],
  };
}
