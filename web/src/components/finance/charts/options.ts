import type { EChartsOption } from "echarts";
import type { CallbackDataParams } from "echarts/types/dist/shared";
import { QCT_COLORS } from "@/components/kpi/charts/theme";
import type { FinanceDashboard } from "@/types/finance";

function compactUsdLabel(value: number | null | undefined): string {
  if (value == null) return "";
  if (Math.abs(value) >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `$${(value / 1_000).toFixed(0)}K`;
  return `$${Math.round(value)}`;
}

function pctLabel(value: number | null | undefined): string {
  if (value == null) return "";
  return `${value.toFixed(0)}%`;
}

export function ytdMonthlyTotalOption(
  chart: NonNullable<FinanceDashboard["ytdMonthlyTotal"]>,
): EChartsOption {
  return {
    tooltip: { trigger: "axis" },
    legend: { data: ["Invoiced", "Trend", "Compliance %"], bottom: 0 },
    grid: { left: 48, right: 48, top: 32, bottom: 48 },
    xAxis: { type: "category", data: chart.months },
    yAxis: [
      { type: "value", name: "USD" },
      { type: "value", name: "%", min: 0, max: 120 },
    ],
    series: [
      {
        name: "Invoiced",
        type: "bar",
        data: chart.invoiced.map((v, i) =>
          chart.forecast[i] != null ? null : v,
        ),
        itemStyle: { color: QCT_COLORS.yellow },
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) => compactUsdLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 9,
          color: "#111111",
        },
      },
      {
        name: "Closing forecast",
        type: "bar",
        data: chart.forecast,
        itemStyle: { color: "#A5A5A5" },
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) => compactUsdLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 9,
          color: "#111111",
        },
      },
      {
        name: "Trend",
        type: "line",
        data: chart.trend,
        lineStyle: { color: "#FFFFFF", type: "dashed" },
        showSymbol: true,
        symbolSize: 4,
      },
      {
        name: "Compliance %",
        type: "line",
        yAxisIndex: 1,
        data: chart.compliancePct,
        lineStyle: { color: QCT_COLORS.green },
        itemStyle: { color: QCT_COLORS.green },
        label: {
          show: true,
          position: "top",
          formatter: (p) => pctLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 9,
          color: QCT_COLORS.green,
        },
      },
    ],
  };
}

export function ytdBlHeatmapOption(
  chart: NonNullable<FinanceDashboard["ytdBlHeatmap"]>,
): EChartsOption {
  const data: [number, number, number][] = [];
  chart.values.forEach((row, yi) => {
    row.forEach((val, xi) => {
      data.push([xi, yi, val]);
    });
  });

  return {
    tooltip: {
      position: "top",
      formatter: (p: unknown) => {
        const params = p as { value?: [number, number, number] };
        const tuple = params.value;
        if (!tuple) return "";
        const [xi, yi, val] = tuple;
        return `${chart.blLabels[yi]}<br/>${chart.months[xi]}: ${val.toLocaleString()}`;
      },
    },
    grid: { left: 100, right: 24, top: 32, bottom: 48 },
    xAxis: { type: "category", data: chart.months, splitArea: { show: true } },
    yAxis: { type: "category", data: chart.blLabels, splitArea: { show: true } },
    visualMap: {
      min: 0,
      max: Math.max(...data.map((d) => d[2]), 1),
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      inRange: { color: ["#CF2417", "#FFEB3B", "#0FD614"] },
    },
    series: [
      {
        type: "heatmap",
        data,
        label: {
          show: true,
          formatter: (p: CallbackDataParams) => {
            const tuple = p.value as [number, number, number] | undefined;
            const val = tuple?.[2];
            if (val == null) return "";
            if (Math.abs(val) >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`;
            if (Math.abs(val) >= 1_000) return `${(val / 1_000).toFixed(0)}K`;
            return String(Math.round(val));
          },
          fontSize: 9,
          color: "#111",
        },
        emphasis: { itemStyle: { shadowBlur: 6 } },
      },
    ],
  };
}

export function bdmGroupedBarOption(
  chart: NonNullable<FinanceDashboard["commercialYtdGrouped"]>,
  yAxisName: string,
  showCustomerCounts = false,
): EChartsOption {
  return {
    tooltip: {
      trigger: "axis",
      formatter: (params: unknown) => {
        const items = Array.isArray(params) ? params : [params];
        const first = items[0] as { axisValue?: string; dataIndex?: number };
        const month = first.axisValue ?? "";
        const idx = first.dataIndex ?? 0;
        return items
          .map((p) => {
            const item = p as { seriesName?: string; value?: number; seriesIndex?: number };
            const series = chart.series[item.seriesIndex ?? 0];
            const count =
              showCustomerCounts && series?.customerCounts
                ? ` · ${series.customerCounts[idx] ?? 0} cust.`
                : "";
            return `<strong>${item.seriesName}</strong>: $${(item.value ?? 0).toLocaleString()}K${count}`;
          })
          .join("<br/>")
          .concat(`<br/><span style="opacity:0.7">${month}</span>`);
      },
    },
    legend: { type: "scroll", bottom: 0, data: chart.series.map((s) => s.name) },
    grid: { left: 48, right: 24, top: 24, bottom: 56 },
    xAxis: { type: "category", data: chart.months },
    yAxis: { type: "value", name: yAxisName },
    series: chart.series.map((s) => ({
      name: s.name,
      type: "bar" as const,
      data: s.data,
      itemStyle: { color: s.color },
      label: showCustomerCounts
        ? {
            show: true,
            position: "top" as const,
            formatter: (p: CallbackDataParams) => {
              const idx = p.dataIndex ?? 0;
              const val = typeof p.value === "number" ? p.value : 0;
              const count = s.customerCounts?.[idx];
              return count != null ? `${val}K\n${count} cust.` : `${val}K`;
            },
            fontSize: 10,
            color: "#ccc",
          }
        : {
            show: true,
            position: "top" as const,
            formatter: "{c}K",
            fontSize: 10,
            color: "#ccc",
          },
    })),
  };
}

export function quotesWonHistoryOption(
  chart: NonNullable<FinanceDashboard["quotesWonHistory"]>,
): EChartsOption {
  return {
    tooltip: { trigger: "axis" },
    legend: { data: ["WON count", "Invoice value"], bottom: 0 },
    grid: { left: 48, right: 48, top: 24, bottom: 48 },
    xAxis: { type: "category", data: chart.periods, axisLabel: { rotate: 45 } },
    yAxis: [
      { type: "value", name: "Count" },
      { type: "value", name: "USD" },
    ],
    series: [
      {
        name: "WON count",
        type: "bar",
        data: chart.quoteCount,
        itemStyle: { color: QCT_COLORS.yellow },
        label: {
          show: true,
          position: "top",
          fontSize: 9,
          color: "#ddd",
        },
      },
      {
        name: "Invoice value",
        type: "line",
        yAxisIndex: 1,
        data: chart.invoiceValue,
        lineStyle: { color: QCT_COLORS.green },
        itemStyle: { color: QCT_COLORS.green },
        label: {
          show: true,
          position: "top",
          formatter: (p) => compactUsdLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 9,
          color: QCT_COLORS.green,
        },
      },
    ],
  };
}
