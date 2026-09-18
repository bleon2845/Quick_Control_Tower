import type { EChartsOption } from "echarts";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { ECHART_BASE, QCT_COLORS, axisStyle, legendStyle, tooltipStyle } from "./theme";

const MAX_BAR_RED = "#EF4444";

function labelValue(params: { value?: unknown }): number {
  const raw = params.value;
  return typeof raw === "number" ? raw : 0;
}

function barBottomLabel(color = "#111111") {
  return {
    show: true,
    position: "insideBottom" as const,
    verticalAlign: "bottom" as const,
    distance: 4,
    formatter: (p: { value?: unknown }) => formatNumber(labelValue(p)),
    fontSize: 10,
    color,
  };
}

function barInsideEndLabel(color = "#111111") {
  return {
    show: true,
    position: "insideRight" as const,
    formatter: (p: { value?: unknown }) => formatNumber(labelValue(p)),
    fontSize: 10,
    color,
  };
}

export function expectedReceivedOption(
  data: Array<{ label: string; expected: number; received: number; expectedTrend: number; receivedTrend: number }>,
): EChartsOption {
  const labels = data.map((d) => d.label);
  return {
    ...ECHART_BASE,
    grid: { ...ECHART_BASE.grid, bottom: 48 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Expected", "Received"] },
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
        label: barBottomLabel("#111111"),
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
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Total Orders", "On Time %"] },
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
        label: barBottomLabel("#111111"),
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        itemStyle: { color: QCT_COLORS.green },
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
          fontSize: 11,
          color: QCT_COLORS.textLight,
        },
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
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Despatched Orders", "On Time %"] },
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
        label: barBottomLabel("#111111"),
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        itemStyle: {
          color: QCT_COLORS.green,
          borderColor: QCT_COLORS.green,
          borderWidth: 2,
        },
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
          fontSize: 11,
          color: QCT_COLORS.textLight,
        },
        yAxisIndex: 1,
      },
    ],
  };
}

export function monthlyInFullOption(
  data: Array<{ label: string; issueOrders: number; inFullPct: number }>,
): EChartsOption {
  const labels = data.map((d) => d.label);
  return {
    ...ECHART_BASE,
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Orders with issue", "In Full %"] },
    xAxis: { type: "category", data: labels, ...axisStyle() },
    yAxis: [
      { type: "value", name: "Orders", ...axisStyle() },
      { type: "value", name: "In Full %", min: 0, max: 100, ...axisStyle() },
    ],
    series: [
      {
        name: "Orders with issue",
        type: "bar",
        data: data.map((d) => d.issueOrders),
        itemStyle: { color: QCT_COLORS.yellow },
        label: barBottomLabel("#111111"),
        yAxisIndex: 0,
      },
      {
        name: "In Full %",
        type: "line",
        data: data.map((d) => d.inFullPct),
        itemStyle: {
          color: QCT_COLORS.green,
          borderColor: QCT_COLORS.green,
          borderWidth: 2,
        },
        lineStyle: { color: QCT_COLORS.green, width: 2 },
        symbolSize: 8,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
          fontSize: 11,
          color: QCT_COLORS.textLight,
        },
        yAxisIndex: 1,
      },
    ],
  };
}

export function volumeTrendOption(
  title: string,
  data: Array<{ label: string; value: number; highlight: boolean }>,
  opts?: { yAxisName?: string; rotateLabels?: boolean },
): EChartsOption {
  const rotateLabels = Boolean(opts?.rotateLabels);
  const showBarLabels = data.length <= 31;
  return {
    ...ECHART_BASE,
    grid: { ...ECHART_BASE.grid, bottom: rotateLabels ? 64 : 48 },
    title: { text: title, textStyle: { color: QCT_COLORS.textLight, fontSize: 13 }, left: 0 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    xAxis: {
      type: "category",
      data: data.map((d) => d.label),
      ...axisStyle(),
      axisLabel: {
        color: QCT_COLORS.text,
        rotate: rotateLabels ? 45 : 0,
        hideOverlap: true,
      },
    },
    yAxis: { type: "value", name: opts?.yAxisName, ...axisStyle() },
    series: [
      {
        type: "bar",
        data: data.map((d) => ({
          value: d.value,
          itemStyle: { color: d.highlight ? MAX_BAR_RED : QCT_COLORS.yellow },
        })),
        label: showBarLabels ? barBottomLabel() : { show: false },
      },
    ],
  };
}

export function channelPieOption(data: Array<{ name: string; value: number; percent: number }>): EChartsOption {
  return {
    ...ECHART_BASE,
    tooltip: { trigger: "item", formatter: "{b}: {c} ({d}%)", ...tooltipStyle() },
    legend: { ...legendStyle(), orient: "vertical", left: 8, top: "middle" },
    series: [
      {
        type: "pie",
        radius: ["40%", "70%"],
        center: ["62%", "50%"],
        data: data.map((d) => ({ name: d.name, value: d.value })),
        label: {
          show: true,
          position: "inside",
          color: "#111111",
          fontSize: 10,
          fontWeight: 600,
          formatter: (p) => {
            const param = p as { value?: number; percent?: number };
            const count = formatNumber(typeof param.value === "number" ? param.value : 0);
            const pct =
              typeof param.percent === "number" ? `${param.percent.toFixed(1)}%` : "";
            return `${count}\n${pct}`;
          },
        },
        labelLine: { show: false },
        itemStyle: {
          borderRadius: 4,
          borderColor: QCT_COLORS.dark,
          borderWidth: 2,
        },
      },
    ],
  };
}

export function weekdayBarOption(data: Array<{ day: string; orders: number }>): EChartsOption {
  const maxOrders = Math.max(...data.map((d) => d.orders), 0);

  return {
    ...ECHART_BASE,
    grid: { ...ECHART_BASE.grid, bottom: 48 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    xAxis: { type: "category", data: data.map((d) => d.day.slice(0, 3)), ...axisStyle() },
    yAxis: { type: "value", name: "Orders", ...axisStyle() },
    series: [
      {
        type: "bar",
        data: data.map((d) => ({
          value: d.orders,
          itemStyle: {
            color: d.orders === maxOrders && maxOrders > 0 ? MAX_BAR_RED : QCT_COLORS.yellow,
          },
        })),
        label: barBottomLabel(),
      },
    ],
  };
}

export function top10BarOption(data: Array<{ name: string; orders: number; items: number }>): EChartsOption {
  const names = data.map((d) => d.name).reverse();
  const ordersReversed = data.map((d) => d.orders).reverse();
  const itemsReversed = data.map((d) => d.items).reverse();
  const maxOrders = Math.max(...data.map((d) => d.orders), 0);

  return {
    ...ECHART_BASE,
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: { ...legendStyle(), data: ["Orders", "Items"] },
    grid: { ...ECHART_BASE.grid, left: 120 },
    xAxis: { type: "value", ...axisStyle() },
    yAxis: { type: "category", data: names, ...axisStyle() },
    series: [
      {
        name: "Orders",
        type: "bar",
        data: ordersReversed.map((orders) => ({
          value: orders,
          itemStyle: {
            color: orders === maxOrders && maxOrders > 0 ? MAX_BAR_RED : QCT_COLORS.yellow,
          },
        })),
        label: barInsideEndLabel(),
      },
      {
        name: "Items",
        type: "bar",
        data: itemsReversed,
        itemStyle: { color: QCT_COLORS.brown },
        label: barInsideEndLabel("#ffffff"),
      },
    ],
  };
}
