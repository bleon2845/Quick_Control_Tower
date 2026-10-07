import type { EChartsOption } from "echarts";
import { formatNumber, formatPct } from "@/lib/kpiFormat";
import { ECHART_BASE, LEDGER_COLORS, axisStyle, legendStyle, tooltipStyle } from "./theme";

const MAX_BAR = LEDGER_COLORS.neg;

function labelValue(params: { value?: unknown }): number {
  const raw = params.value;
  return typeof raw === "number" ? raw : 0;
}

function barBottomLabel(color: string = LEDGER_COLORS.labelOnDark) {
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

function barInsideEndLabel(color: string = LEDGER_COLORS.labelOnDark) {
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
        itemStyle: { color: LEDGER_COLORS.series[3], opacity: 0.85 },
        barGap: "-100%",
      },
      {
        name: "Received",
        type: "bar",
        data: data.map((d) => d.received),
        itemStyle: { color: LEDGER_COLORS.ink },
        label: barBottomLabel(LEDGER_COLORS.labelOnDark),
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
        itemStyle: { color: LEDGER_COLORS.ink },
        label: barBottomLabel(LEDGER_COLORS.labelOnDark),
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        itemStyle: { color: LEDGER_COLORS.gold },
        lineStyle: { color: LEDGER_COLORS.gold, width: 2 },
        symbolSize: 8,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
          fontSize: 11,
          color: LEDGER_COLORS.mid,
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
        itemStyle: { color: LEDGER_COLORS.ink },
        label: barBottomLabel(LEDGER_COLORS.labelOnDark),
        yAxisIndex: 0,
      },
      {
        name: "On Time %",
        type: "line",
        data: data.map((d) => d.onTimePct),
        itemStyle: {
          color: LEDGER_COLORS.compliance,
          borderColor: LEDGER_COLORS.compliance,
          borderWidth: 2,
        },
        lineStyle: { color: LEDGER_COLORS.compliance, width: 2 },
        symbolSize: 8,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
          fontSize: 11,
          color: LEDGER_COLORS.labelOutside,
        },
        yAxisIndex: 1,
      },
    ],
  };
}

export function monthlyInFullOption(
  data: Array<{
    label: string;
    issueOrders: number;
    inFullPct: number;
    totalOrders?: number;
    approvedOrders?: number;
    deniedOrders?: number;
    pendingOrders?: number;
  }>,
  opts?: {
    showInFullPct?: boolean;
    labels?: {
      totalOrders: string;
      issues: string;
      approved: string;
      denied: string;
      pending: string;
      inFullPct: string;
    };
  },
): EChartsOption {
  const showInFullPct = opts?.showInFullPct !== false;
  const labels = {
    totalOrders: opts?.labels?.totalOrders ?? "Total Orders",
    issues: opts?.labels?.issues ?? "Issues",
    approved: opts?.labels?.approved ?? "Approved",
    denied: opts?.labels?.denied ?? "Denied",
    pending: opts?.labels?.pending ?? "Pending",
    inFullPct: opts?.labels?.inFullPct ?? "In Full %",
  };
  const axisLabels = data.map((d) => d.label);
  const issueSeries = {
    name: labels.issues,
    type: "bar" as const,
    data: data.map((d) => d.issueOrders),
    itemStyle: { color: LEDGER_COLORS.ink },
    label: barBottomLabel(LEDGER_COLORS.labelOnDark),
    yAxisIndex: 0,
  };
  const inFullSeries = {
    name: labels.inFullPct,
    type: "line" as const,
    data: data.map((d) => d.inFullPct),
    itemStyle: {
      color: LEDGER_COLORS.compliance,
      borderColor: LEDGER_COLORS.compliance,
      borderWidth: 2,
    },
    lineStyle: { color: LEDGER_COLORS.compliance, width: 2 },
    symbolSize: 8,
    label: {
      show: true,
      position: "top" as const,
      distance: 6,
      formatter: (p: { value?: unknown }) => formatPct(labelValue(p)),
      fontSize: 11,
      color: LEDGER_COLORS.labelOutside,
    },
    yAxisIndex: 1,
  };
  return {
    ...ECHART_BASE,
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48, right: showInFullPct ? 48 : 24 },
    tooltip: {
      trigger: "axis",
      ...tooltipStyle(),
      formatter: (params: unknown) => {
        const items = Array.isArray(params) ? params : [params];
        const first = (items[0] ?? {}) as { dataIndex?: number; axisValue?: string; marker?: string };
        const point = data[first.dataIndex ?? 0];
        if (!point) return "";
        const rows = [
          `<div>${String(first.axisValue ?? point.label)}</div>`,
          `${labels.totalOrders}: ${formatNumber(point.totalOrders ?? 0)}`,
          `${first.marker ?? ""} ${labels.issues}: ${formatNumber(point.issueOrders)}`,
          `${labels.approved}: ${formatNumber(point.approvedOrders ?? 0)}`,
          `${labels.denied}: ${formatNumber(point.deniedOrders ?? 0)}`,
          `${labels.pending}: ${formatNumber(point.pendingOrders ?? 0)}`,
        ];
        if (showInFullPct) {
          rows.push(`${labels.inFullPct}: ${formatPct(point.inFullPct)}`);
        }
        return rows.join("<br/>");
      },
    },
    legend: {
      ...legendStyle(),
      data: showInFullPct ? [labels.issues, labels.inFullPct] : [labels.issues],
    },
    xAxis: { type: "category", data: axisLabels, ...axisStyle() },
    yAxis: showInFullPct
      ? [
          { type: "value", name: "Orders", ...axisStyle() },
          { type: "value", name: labels.inFullPct, min: 0, max: 100, ...axisStyle() },
        ]
      : [{ type: "value", name: "Orders", ...axisStyle() }],
    series: showInFullPct ? [issueSeries, inFullSeries] : [issueSeries],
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
    title: { text: title, textStyle: { color: LEDGER_COLORS.ink, fontSize: 13 }, left: 0 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    xAxis: {
      type: "category",
      data: data.map((d) => d.label),
      ...axisStyle(),
      axisLabel: {
        color: LEDGER_COLORS.ink2,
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
          itemStyle: { color: d.highlight ? MAX_BAR : LEDGER_COLORS.ink },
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
          color: LEDGER_COLORS.labelOnDark,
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
          borderColor: LEDGER_COLORS.surface,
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
            color: d.orders === maxOrders && maxOrders > 0 ? MAX_BAR : LEDGER_COLORS.ink,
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
            color: orders === maxOrders && maxOrders > 0 ? MAX_BAR : LEDGER_COLORS.ink,
          },
        })),
        label: barInsideEndLabel(),
      },
      {
        name: "Items",
        type: "bar",
        data: itemsReversed,
        itemStyle: { color: LEDGER_COLORS.series[2] },
        label: barInsideEndLabel(LEDGER_COLORS.labelOnDark),
      },
    ],
  };
}
