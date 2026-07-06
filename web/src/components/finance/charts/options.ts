import type { EChartsOption } from "echarts";
import type { CallbackDataParams } from "echarts/types/dist/shared";
import { QCT_COLORS } from "@/components/kpi/charts/theme";
import type { FinanceDashboard } from "@/types/finance";

function compactUsdLabel(value: number | null | undefined): string {
  if (value == null) return "";
  if (Math.abs(value) >= 1_000_000) return `$${Math.round(value / 1_000_000)}M`;
  if (Math.abs(value) >= 1_000) return `$${Math.round(value / 1_000)}K`;
  return `$${Math.round(value).toLocaleString()}`;
}

function pctLabel(value: number | null | undefined): string {
  if (value == null) return "";
  return `${Math.round(value)}%`;
}

function formatTooltipUsd(value: number | null | undefined): string {
  if (value == null) return "—";
  return `$${Math.round(value).toLocaleString()}`;
}

function monthlyTooltipFormatter(params: unknown): string {
  const items = (Array.isArray(params) ? params : [params]) as Array<
    CallbackDataParams & { axisValue?: string }
  >;
  if (!items.length) return "";
  const header = String(items[0].axisValue ?? "");
  const lines = items
    .filter((p) => p.seriesName !== "Closing forecast")
    .map((p) => {
      const val = typeof p.value === "number" ? p.value : null;
      if (p.seriesName === "Compliance %") {
        return `${p.marker ?? ""}${p.seriesName}: ${pctLabel(val)}`;
      }
      return `${p.marker ?? ""}${p.seriesName}: ${formatTooltipUsd(val)}`;
    });
  return `${header}<br/>${lines.join("<br/>")}`;
}

export function ytdMonthlyTotalOption(
  chart: NonNullable<FinanceDashboard["ytdMonthlyTotal"]>,
): EChartsOption {
  const barData = chart.invoiced.map((v, i) =>
    chart.forecast[i] != null ? chart.forecast[i] : v,
  );
  const barColors = chart.invoiced.map((_, i) =>
    chart.forecast[i] != null ? "#A5A5A5" : QCT_COLORS.yellow,
  );

  return {
    tooltip: { trigger: "axis", formatter: monthlyTooltipFormatter },
    legend: { data: ["Invoiced", "Trend", "Compliance %"], bottom: 0 },
    grid: { left: 48, right: 48, top: 32, bottom: 56 },
    xAxis: {
      type: "category",
      data: chart.months,
      axisTick: { alignWithLabel: true },
    },
    yAxis: [
      { type: "value", name: "USD" },
      { type: "value", name: "%", min: 0, max: 120 },
    ],
    series: [
      {
        name: "Invoiced",
        type: "bar",
        barWidth: "52%",
        data: barData.map((value, i) => ({
          value,
          itemStyle: { color: barColors[i] },
        })),
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) => compactUsdLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 10,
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
          fontSize: 10,
          color: QCT_COLORS.green,
        },
      },
    ],
  };
}

function heatmapAmountLabel(amount: number): string {
  return Math.round(amount).toLocaleString("en-US");
}

function heatmapCellLabel(amount: number, pct: number | null | undefined): string {
  const amountStr = heatmapAmountLabel(amount);
  if (pct == null || Number.isNaN(pct)) return amountStr;
  return `${amountStr} (${pct.toFixed(1)}%)`;
}

export function ytdBlHeatmapOption(
  chart: NonNullable<FinanceDashboard["ytdBlHeatmap"]>,
): EChartsOption {
  const pctMatrix = chart.pctValues ?? chart.values.map((row) => row.map(() => null));

  const data: [number, number, number][] = [];
  chart.values.forEach((row, yi) => {
    row.forEach((amount, xi) => {
      data.push([xi, yi, amount]);
    });
  });

  const maxVal = Math.max(...data.map((d) => d[2]), 1);

  return {
    tooltip: {
      position: "top",
      formatter: (p: unknown) => {
        const params = p as { value?: [number, number, number] };
        const tuple = params.value;
        if (!tuple) return "";
        const [xi, yi] = tuple;
        const amount = chart.values[yi]?.[xi];
        const pct = pctMatrix[yi]?.[xi];
        if (amount == null) return "";
        const pctLine =
          pct != null && !Number.isNaN(pct)
            ? `<br/>Budget compliance: ${pct.toFixed(1)}%`
            : "";
        return `${chart.blLabels[yi]}<br/>${chart.months[xi]}: $${heatmapAmountLabel(amount)}${pctLine}`;
      },
    },
    grid: { left: 100, right: 24, top: 32, bottom: 88 },
    xAxis: {
      type: "category",
      data: chart.months,
      splitArea: { show: true },
      axisTick: { alignWithLabel: true },
    },
    yAxis: { type: "category", data: chart.blLabels, splitArea: { show: true } },
    visualMap: {
      min: 0,
      max: maxVal,
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 4,
      itemWidth: 14,
      itemHeight: 120,
      textStyle: { color: "#ccc", fontSize: 10 },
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
            if (!tuple) return "";
            const [xi, yi] = tuple;
            const amount = chart.values[yi]?.[xi];
            if (amount == null) return "";
            return heatmapCellLabel(amount, pctMatrix[yi]?.[xi]);
          },
          fontSize: 11,
          fontWeight: "bold",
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
            return `<strong>${item.seriesName}</strong>: $${Math.round(item.value ?? 0).toLocaleString()}K${count}`;
          })
          .join("<br/>")
          .concat(`<br/><span style="opacity:0.7">${month}</span>`);
      },
    },
    legend: { type: "scroll", bottom: 0, data: chart.series.map((s) => s.name) },
    grid: { left: 48, right: 24, top: 24, bottom: 56 },
    xAxis: { type: "category", data: chart.months, axisTick: { alignWithLabel: true } },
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
  const counts = chart.quoteCount.map((v) => Number(v));
  const trend =
    counts.length <= 1
      ? [...counts]
      : counts.map((_, i) => {
          const xs = counts.map((_, idx) => idx);
          const meanX = xs.reduce((a, b) => a + b, 0) / xs.length;
          const meanY = counts.reduce((a, b) => a + b, 0) / counts.length;
          const denom = xs.reduce((acc, x) => acc + (x - meanX) ** 2, 0);
          if (denom === 0) return meanY;
          const slope =
            xs.reduce((acc, x, idx) => acc + (x - meanX) * (counts[idx] - meanY), 0) / denom;
          const intercept = meanY - slope * meanX;
          return slope * i + intercept;
        });

  return {
    tooltip: { trigger: "axis" },
    legend: { data: ["WON count", "Trend", "Invoice value"], bottom: 0 },
    grid: { left: 48, right: 48, top: 32, bottom: 56 },
    xAxis: {
      type: "category",
      data: chart.periods,
      axisTick: { alignWithLabel: true },
    },
    yAxis: [
      { type: "value", name: "Count" },
      { type: "value", name: "USD" },
    ],
    series: [
      {
        name: "WON count",
        type: "bar",
        barWidth: "52%",
        data: counts,
        itemStyle: { color: QCT_COLORS.yellow },
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) =>
            p.value != null ? Math.round(Number(p.value)).toLocaleString() : "",
          fontSize: 10,
          color: "#111111",
        },
      },
      {
        name: "Trend",
        type: "line",
        data: trend,
        lineStyle: { color: "#FFFFFF", type: "dashed" },
        showSymbol: true,
        symbolSize: 4,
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
          fontSize: 10,
          color: QCT_COLORS.green,
        },
      },
    ],
  };
}
