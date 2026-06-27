import type { EChartsOption } from "echarts";
import { ECHART_BASE, QCT_COLORS, axisStyle, legendStyle, tooltipStyle } from "./theme";

export function expectedReceivedOption(
  data: Array<{ label: string; expected: number; received: number; expectedTrend: number; receivedTrend: number }>,
): EChartsOption {
  const labels = data.map((d) => d.label);
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Expected", "Received", "Expected Trend", "Received Trend"] },
    xAxis: { type: "category", data: labels, ...axisStyle() },
    yAxis: { type: "value", name: "Units", ...axisStyle() },
    series: [
      {
        name: "Expected",
        type: "bar",
        data: data.map((d) => d.expected),
        itemStyle: { color: QCT_COLORS.brown, opacity: 0.55 },
        barGap: "-100%",
      },
      {
        name: "Received",
        type: "bar",
        data: data.map((d) => d.received),
        itemStyle: { color: QCT_COLORS.yellow },
      },
      {
        name: "Expected Trend",
        type: "line",
        data: data.map((d) => d.expectedTrend),
        lineStyle: { color: QCT_COLORS.yellowLight, type: "dotted" },
        symbol: "none",
      },
      {
        name: "Received Trend",
        type: "line",
        data: data.map((d) => d.receivedTrend),
        lineStyle: { color: QCT_COLORS.gray, type: "dashed" },
        symbol: "none",
      },
    ],
  };
}

export function ordersOnTimeOption(
  data: Array<{
    label: string;
    totalOrders: number;
    onTimePct: number;
    ordersTrend: number;
    onTimePctTrend: number;
  }>,
): EChartsOption {
  const labels = data.map((d) => d.label);
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Total Orders", "Orders Trend", "On Time %", "On Time % Trend"] },
    xAxis: { type: "category", data: labels, ...axisStyle() },
    yAxis: [
      { type: "value", name: "Orders", ...axisStyle() },
      { type: "value", name: "On Time %", min: 0, max: 100, ...axisStyle() },
    ],
    series: [
      {
        name: "Total Orders",
        type: "bar",
        data: data.map((d) => d.totalOrders),
        itemStyle: { color: QCT_COLORS.yellow },
        yAxisIndex: 0,
      },
      {
        name: "Orders Trend",
        type: "line",
        data: data.map((d) => d.ordersTrend),
        lineStyle: { color: QCT_COLORS.gray, type: "dashed" },
        symbol: "none",
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        itemStyle: { color: QCT_COLORS.green },
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        yAxisIndex: 1,
      },
      {
        name: "On Time % Trend",
        type: "line",
        data: data.map((d) => d.onTimePctTrend),
        lineStyle: { color: QCT_COLORS.yellowLight, type: "dotted" },
        symbol: "none",
        yAxisIndex: 1,
      },
    ],
  };
}

export function monthlyDespatchedOption(
  data: Array<{ label: string; totalOrders: number; onTimePct: number; onTimePctTrend?: number }>,
): EChartsOption {
  const labels = data.map((d) => d.label);
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Despatched Orders", "On Time %", "On Time % Trend"] },
    xAxis: { type: "category", data: labels, ...axisStyle() },
    yAxis: [
      { type: "value", name: "Orders", ...axisStyle() },
      { type: "value", name: "On Time %", min: 0, max: 100, ...axisStyle() },
    ],
    series: [
      {
        name: "Despatched Orders",
        type: "bar",
        data: data.map((d) => d.totalOrders),
        itemStyle: { color: QCT_COLORS.yellow },
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        yAxisIndex: 1,
      },
      {
        name: "On Time % Trend",
        type: "line",
        data: data.map((d) => d.onTimePctTrend ?? d.onTimePct),
        lineStyle: { color: QCT_COLORS.yellowLight, type: "dotted" },
        symbol: "none",
        yAxisIndex: 1,
      },
    ],
  };
}

export function volumeTrendOption(
  title: string,
  data: Array<{ label: string; value: number; highlight: boolean }>,
): EChartsOption {
  return {
    ...ECHART_BASE,
    title: { text: title, textStyle: { color: QCT_COLORS.textLight, fontSize: 13 }, left: 0 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    xAxis: { type: "category", data: data.map((d) => d.label), ...axisStyle() },
    yAxis: { type: "value", ...axisStyle() },
    series: [
      {
        type: "bar",
        data: data.map((d) => ({
          value: d.value,
          itemStyle: { color: d.highlight ? QCT_COLORS.green : QCT_COLORS.yellow },
        })),
      },
    ],
  };
}

export function channelPieOption(data: Array<{ name: string; value: number; percent: number }>): EChartsOption {
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "item", formatter: "{b}: {c} ({d}%)", ...tooltipStyle() },
    legend: { ...legendStyle(), orient: "vertical", right: 0, top: "middle" },
    series: [
      {
        type: "pie",
        radius: ["40%", "70%"],
        center: ["40%", "50%"],
        data: data.map((d) => ({ name: d.name, value: d.value })),
        label: { color: QCT_COLORS.text },
        itemStyle: {
          borderRadius: 4,
          borderColor: QCT_COLORS.dark,
          borderWidth: 2,
        },
      },
    ],
  };
}

export function weekdayBarOption(title: string, data: Array<{ day: string; orders: number }>): EChartsOption {
  return {
    ...ECHART_BASE,
    title: { text: title, textStyle: { color: QCT_COLORS.textLight, fontSize: 13 }, left: 0 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    xAxis: { type: "category", data: data.map((d) => d.day.slice(0, 3)), ...axisStyle() },
    yAxis: { type: "value", name: "Orders", ...axisStyle() },
    series: [
      {
        type: "bar",
        data: data.map((d) => d.orders),
        itemStyle: { color: QCT_COLORS.yellow },
      },
    ],
  };
}

export function top10BarOption(
  title: string,
  data: Array<{ name: string; orders: number; items: number }>,
): EChartsOption {
  const names = data.map((d) => d.name).reverse();
  return {
    ...ECHART_BASE,
    title: { text: title, textStyle: { color: QCT_COLORS.textLight, fontSize: 13 }, left: 0 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Orders", "Items"] },
    grid: { ...ECHART_BASE.grid, left: 120 },
    xAxis: { type: "value", ...axisStyle() },
    yAxis: { type: "category", data: names, ...axisStyle() },
    series: [
      {
        name: "Orders",
        type: "bar",
        data: data.map((d) => d.orders).reverse(),
        itemStyle: { color: QCT_COLORS.yellow },
      },
      {
        name: "Items",
        type: "bar",
        data: data.map((d) => d.items).reverse(),
        itemStyle: { color: QCT_COLORS.brown },
      },
    ],
  };
}
