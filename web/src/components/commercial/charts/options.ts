"use client";

import type {
  CommercialDealsCreatedChart,
  CommercialMonthlyManagementOwner,
  CommercialPipelineRow,
} from "@/types/commercial";
import {
  QCT_COLORS,
  ECHART_BASE,
  axisStyle,
  tooltipStyle,
  legendStyle,
} from "@/components/kpi/charts/theme";
import { chartMotion } from "@/components/kpi/charts/echartsCore";
import { formatNumber, formatPct } from "@/lib/kpiFormat";

const TOTAL_DOT = "#A5A5A5";
const WON_DOT = QCT_COLORS.yellow;

function moneyCompact(n: number): string {
  if (!Number.isFinite(n)) return "$0";
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `$${formatNumber(Math.round(n / 1000))}k`;
  return `$${formatNumber(Math.round(n))}`;
}

function rowTotalAmount(r: CommercialPipelineRow): number {
  return r.totalAmount ?? r.pipelineTotal ?? r.openAmount + (r.wonAmount ?? r.closedAmount ?? 0);
}

function rowWonAmount(r: CommercialPipelineRow): number {
  return r.wonAmount ?? r.closedAmount ?? 0;
}

function rowWonDeals(r: CommercialPipelineRow): number {
  return r.wonDeals ?? r.closedDeals ?? 0;
}

function rowTotalDeals(r: CommercialPipelineRow): number {
  return r.totalDeals ?? r.openDeals + rowWonDeals(r) + (r.lostDeals ?? 0);
}

/** Dumbbell horizontal: Total Amount (gray) vs Won Amount (yellow) by commercial. */
export function pipelineDumbbellOption(
  rows: CommercialPipelineRow[],
): Record<string, unknown> | null {
  if (!rows.length) return null;

  // Chart top = highest total amount (rows already sorted desc).
  const ordered = [...rows].reverse();
  const categories = ordered.map((r) => r.ownerName);
  const motion = chartMotion(ordered.length * 2);
  const maxAmt = Math.max(0, ...ordered.flatMap((r) => [rowTotalAmount(r), rowWonAmount(r)]));
  const xMax = maxAmt > 0 ? maxAmt * 1.12 : 1;

  const customData = ordered.map((r, i) => [i, rowTotalAmount(r), rowWonAmount(r)]);

  return {
    ...ECHART_BASE,
    ...motion,
    grid: { left: 168, right: 72, top: 40, bottom: 40, containLabel: false },
    tooltip: {
      trigger: "item",
      ...tooltipStyle(),
      formatter: (p: { dataIndex?: number }) => {
        const idx = typeof p.dataIndex === "number" ? p.dataIndex : 0;
        const r = ordered[idx];
        if (!r) return "";
        return [
          `<strong>${r.ownerName}</strong>`,
          `Total: $${formatNumber(Math.round(rowTotalAmount(r)))} (${rowTotalDeals(r)})`,
          `Won: $${formatNumber(Math.round(rowWonAmount(r)))} (${rowWonDeals(r)})`,
          `Conv.: ${formatPct(r.conversionPct)}`,
        ].join("<br/>");
      },
    },
    legend: {
      ...legendStyle(),
      data: [
        { name: "Total Amount", itemStyle: { color: TOTAL_DOT } },
        { name: "Won Amount", itemStyle: { color: WON_DOT } },
      ],
    },
    xAxis: {
      type: "value",
      min: 0,
      max: xMax,
      ...axisStyle(),
      axisLabel: {
        color: QCT_COLORS.text,
        formatter: (v: number) => moneyCompact(v),
      },
      splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
    },
    yAxis: {
      type: "category",
      data: categories,
      ...axisStyle(),
      axisLabel: {
        color: QCT_COLORS.textLight,
        fontSize: 11,
        fontWeight: 600,
        width: 150,
        overflow: "truncate",
        formatter: (name: string) => {
          const r = ordered.find((x) => x.ownerName === name);
          if (!r) return name;
          return `{name|${name}}\n{sub|${rowTotalDeals(r)} total · ${rowWonDeals(r)} won · ${formatPct(r.conversionPct)}}`;
        },
        rich: {
          name: { color: "#ffffff", fontWeight: 600, fontSize: 11, lineHeight: 16 },
          sub: { color: QCT_COLORS.gray, fontSize: 10, lineHeight: 14, fontWeight: 400 },
        },
      },
    },
    series: [
      {
        name: "Total Amount",
        type: "custom",
        renderItem: (
          _params: unknown,
          api: {
            value: (dim: number) => number;
            coord: (point: number[]) => number[];
          },
        ) => {
          const cat = api.value(0);
          const totalVal = api.value(1);
          const wonVal = api.value(2);
          const totalPt = api.coord([totalVal, cat]);
          const wonPt = api.coord([wonVal, cat]);
          return {
            type: "group",
            children: [
              {
                type: "line",
                shape: {
                  x1: totalPt[0],
                  y1: totalPt[1],
                  x2: wonPt[0],
                  y2: wonPt[1],
                },
                style: { stroke: "rgba(255,255,255,0.28)", lineWidth: 2 },
                silent: true,
              },
              {
                type: "circle",
                shape: { cx: totalPt[0], cy: totalPt[1], r: 7 },
                style: { fill: TOTAL_DOT },
              },
              {
                type: "circle",
                shape: { cx: wonPt[0], cy: wonPt[1], r: 7 },
                style: { fill: WON_DOT },
              },
              {
                type: "text",
                style: {
                  text: `$${formatNumber(Math.round(totalVal))}`,
                  x: totalPt[0],
                  y: totalPt[1] - 14,
                  fill: "#ffffff",
                  font: "10px Inter, sans-serif",
                  align: "center",
                  verticalAlign: "bottom",
                },
                silent: true,
              },
              {
                type: "text",
                style: {
                  text: `$${formatNumber(Math.round(wonVal))}`,
                  x: wonPt[0],
                  y: wonPt[1] - 14,
                  fill: WON_DOT,
                  font: "10px Inter, sans-serif",
                  align: "center",
                  verticalAlign: "bottom",
                },
                silent: true,
              },
            ],
          };
        },
        encode: { x: [1, 2], y: 0 },
        data: customData,
        z: 2,
      },
      // Invisible legends helpers
      {
        name: "Won Amount",
        type: "scatter",
        data: [],
        itemStyle: { color: WON_DOT },
      },
    ],
  };
}

/**
 * Deals Monthly — combo (graphs-ui / Outbound monthlyDespatched).
 * Bars: deals created (yellow).
 * Left axis: red Target line (80 team / 20 per owner).
 * Right axis: % Compliance vs target (sky) + % Won (green).
 */
export function dealsCreatedComboOption(
  chart: CommercialDealsCreatedChart,
  _title: string,
  mode: "summary" | "detail" = "summary",
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const motion = chartMotion(chart.periods.length);
  const targetTotal = chart.target ?? 80;
  const targetPerOwner = chart.targetPerOwner ?? 20;
  const showBarLabels = chart.periods.length <= 24;
  const TARGET_RED = "#EF4444";
  const COMPLIANCE_SKY = "#38BDF8";

  const compliance =
    chart.compliancePct ??
    chart.totalDeals.map((t) =>
      targetTotal > 0 ? Math.round((t / targetTotal) * 1000) / 10 : 0,
    );
  const wonPct =
    chart.wonPct ??
    chart.periods.map((_, i) => {
      const created = Number(chart.totalDeals[i] ?? 0);
      const won = Number(chart.wonDeals?.[i] ?? 0);
      return created > 0 ? Math.round((won / created) * 1000) / 10 : 0;
    });

  if (mode === "detail") {
    const detailCompliance = chart.periods.map((_, i) => {
      const vals = chart.series.map((s) => Number(s.data[i] ?? 0));
      if (!vals.length || targetPerOwner <= 0) return 0;
      const avg =
        vals.reduce((sum, v) => sum + (v / targetPerOwner) * 100, 0) / vals.length;
      return Math.round(avg * 10) / 10;
    });
    const maxBar = Math.max(0, ...chart.series.flatMap((s) => s.data.map(Number)));
    const { leftMax, rightMax } = alignedAxisMax(
      targetPerOwner,
      [...wonPct, ...detailCompliance],
      maxBar,
    );

    return {
      ...ECHART_BASE,
      ...motion,
      grid: { ...ECHART_BASE.grid, bottom: 48, top: 48, right: 56 },
      tooltip: { trigger: "axis", ...tooltipStyle() },
      legend: {
        ...legendStyle(),
        type: "scroll",
        data: [
          ...chart.series.map((s) => s.name),
          `Target (${targetPerOwner})`,
          "% Compliance",
          "% Won",
        ],
      },
      xAxis: {
        type: "category",
        data: chart.periods,
        ...axisStyle(),
        axisLabel: {
          color: QCT_COLORS.text,
          rotate: chart.periods.length > 12 ? 45 : 0,
        },
      },
      yAxis: [
        {
          type: "value",
          name: "Deals",
          min: 0,
          max: leftMax,
          minInterval: 1,
          ...axisStyle(),
        },
        {
          type: "value",
          name: "%",
          min: 0,
          max: rightMax,
          ...axisStyle(),
          axisLabel: { color: QCT_COLORS.text, formatter: "{value}%" },
          splitLine: { show: false },
        },
      ],
      series: [
        ...chart.series.map((s, idx) => ({
          name: s.name,
          type: "bar",
          data: s.data,
          barMaxWidth: 22,
          itemStyle: { color: ownerBarColor(s.color, idx) },
          label: showBarLabels ? barCountLabel() : { show: false },
          yAxisIndex: 0,
          z: 2,
        })),
        targetLineSeries(targetPerOwner, chart.periods.length, TARGET_RED),
        complianceLineSeries(detailCompliance, COMPLIANCE_SKY),
        wonLineSeries(wonPct),
      ],
    };
  }

  const maxBar = Math.max(0, ...chart.totalDeals);
  const { leftMax, rightMax } = alignedAxisMax(targetTotal, [...wonPct, ...compliance], maxBar);

  return {
    ...ECHART_BASE,
    ...motion,
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48, right: 56 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: {
      ...legendStyle(),
      data: ["Deals Created", `Target (${targetTotal})`, "% Compliance", "% Won"],
    },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axisStyle(),
      axisLabel: {
        color: QCT_COLORS.text,
        rotate: chart.periods.length > 12 ? 45 : 0,
      },
    },
    yAxis: [
      {
        type: "value",
        name: "Deals",
        min: 0,
        max: leftMax,
        minInterval: 1,
        ...axisStyle(),
      },
      {
        type: "value",
        name: "%",
        min: 0,
        max: rightMax,
        ...axisStyle(),
        axisLabel: { color: QCT_COLORS.text, formatter: "{value}%" },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: "Deals Created",
        type: "bar",
        data: chart.totalDeals,
        itemStyle: { color: QCT_COLORS.yellow },
        label: showBarLabels ? barCountLabel() : { show: false },
        yAxisIndex: 0,
        z: 1,
      },
      targetLineSeries(targetTotal, chart.periods.length, TARGET_RED),
      complianceLineSeries(compliance, COMPLIANCE_SKY),
      wonLineSeries(wonPct),
    ],
  };
}

/** Barras agrupadas: deals por probabilidad (50/75/90) y fecha. */
export function prospectingProbabilityBarOption(
  chart: { periods: string[]; series: { name: string; data: number[]; color: string }[] },
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const axis = axisStyle();
  const motion = chartMotion(chart.periods.length);
  const pointCount = chart.periods.length * Math.max(1, chart.series.length);

  return {
    ...ECHART_BASE,
    ...chartMotion(pointCount),
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: {
      ...legendStyle(),
      bottom: 0,
      textStyle: { color: QCT_COLORS.text },
    },
    grid: { left: 48, right: 24, top: 32, bottom: 56, containLabel: true },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axis,
      axisLabel: { color: QCT_COLORS.text, rotate: chart.periods.length > 12 ? 45 : 0 },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: "Deals",
      nameTextStyle: { color: QCT_COLORS.gray },
      axisLabel: { color: QCT_COLORS.text },
      splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
    },
    series: chart.series.map((s) => ({
      name: s.name,
      type: "bar",
      data: s.data,
      barMaxWidth: 28,
      itemStyle: { color: s.color },
      label: {
        show: chart.periods.length <= 24,
        position: "top",
        color: "#ccc",
        fontSize: 10,
        fontFamily: "Inter",
      },
      ...motion,
    })),
  };
}

/** Target T maps to 100% on the right axis. */
function alignedAxisMax(
  target: number,
  pctSeries: number[],
  maxBar: number,
): { leftMax: number; rightMax: number } {
  const safeTarget = target > 0 ? target : 1;
  const peakPct = Math.max(100, ...pctSeries.map((v) => Number(v) || 0), 0);
  const peakFromBars = maxBar > 0 ? (maxBar / safeTarget) * 100 : 100;
  const rightMax = Math.max(100, Math.ceil(Math.max(peakPct, peakFromBars) / 10) * 10);
  const leftMax = safeTarget * (rightMax / 100);
  return { leftMax, rightMax };
}

/** Bar datalabel: count only (insideBottom). */
function barCountLabel() {
  return {
    show: true,
    position: "insideBottom" as const,
    verticalAlign: "bottom" as const,
    distance: 4,
    formatter: (p: { value?: unknown }) => {
      const raw = p.value;
      const n = typeof raw === "number" ? raw : Number(raw);
      return Number.isFinite(n) ? formatNumber(n) : "";
    },
    fontSize: 10,
    color: "#111111",
  };
}

function targetLineSeries(target: number, periodCount: number, color: string) {
  return {
    name: `Target (${target})`,
    type: "line",
    data: Array.from({ length: periodCount }, () => target),
    symbol: "none",
    lineStyle: { width: 2, type: "solid", color },
    itemStyle: { color },
    yAxisIndex: 0,
    z: 4,
  };
}

function complianceLineSeries(compliance: number[], color: string) {
  return {
    name: "% Compliance",
    type: "line",
    data: compliance,
    smooth: false,
    symbol: "circle",
    symbolSize: 8,
    itemStyle: {
      color,
      borderColor: color,
      borderWidth: 2,
    },
    lineStyle: { color, width: 2 },
    label: {
      show: true,
      position: "bottom",
      distance: 6,
      formatter: (p: { value?: unknown }) => {
        const raw = p.value;
        const n = typeof raw === "number" ? raw : Number(raw);
        return Number.isFinite(n) ? formatPct(n) : "";
      },
      fontSize: 10,
      color,
    },
    yAxisIndex: 1,
    z: 3,
  };
}

function wonLineSeries(wonPct: number[]) {
  return {
    name: "% Won",
    type: "line",
    data: wonPct,
    smooth: false,
    symbol: "circle",
    symbolSize: 8,
    itemStyle: {
      color: QCT_COLORS.green,
      borderColor: QCT_COLORS.green,
      borderWidth: 2,
    },
    lineStyle: { color: QCT_COLORS.green, width: 2 },
    label: {
      show: true,
      position: "top",
      distance: 6,
      formatter: (p: { value?: unknown }) => {
        const raw = p.value;
        const n = typeof raw === "number" ? raw : Number(raw);
        return Number.isFinite(n) ? formatPct(n) : "";
      },
      fontSize: 11,
      color: QCT_COLORS.textLight,
    },
    yAxisIndex: 1,
    z: 3,
  };
}

const OWNER_FALLBACK = [
  QCT_COLORS.yellow,
  QCT_COLORS.green,
  QCT_COLORS.yellowLight,
  QCT_COLORS.brown,
  QCT_COLORS.gray,
  "#5B9BD5",
  "#ED7D31",
  "#4472C4",
];

function ownerBarColor(preferred: string | undefined, idx: number): string {
  if (preferred && /^#[0-9A-Fa-f]{6}$/.test(preferred)) return preferred;
  return OWNER_FALLBACK[idx % OWNER_FALLBACK.length];
}

const CREATED_LINE = "#A5A5A5";
const CLOSED_LINE = QCT_COLORS.yellow;
const TARGET_RED = "#EF4444";
const WON_PCT_GREEN = QCT_COLORS.green;

/** Single commercial: monthly created vs closed (won) + target 20 + % Won. */
export function monthlyManagementOption(
  owner: CommercialMonthlyManagementOwner,
  periodLabels: string[],
  targetPerOwner = 20,
  labels?: { created: string; closed: string; target: string; wonPct: string },
): Record<string, unknown> | null {
  if (!periodLabels.length || !owner.created.length) return null;

  const createdLabel = labels?.created ?? "Deals creados";
  const closedLabel = labels?.closed ?? "Deals cerrados";
  const targetLabel = labels?.target ?? "Target";
  const wonPctLabel = labels?.wonPct ?? "% Won";
  const motion = chartMotion(periodLabels.length * 3);

  const wonPct = periodLabels.map((_, i) => {
    const created = Number(owner.created[i] ?? 0);
    const closed = Number(owner.closed[i] ?? 0);
    return created > 0 ? Math.round((closed / created) * 1000) / 10 : 0;
  });

  const maxBar = Math.max(
    targetPerOwner,
    ...owner.created.map(Number),
    ...owner.closed.map(Number),
  );
  const { leftMax, rightMax } = alignedAxisMax(targetPerOwner, wonPct, maxBar);
  const lastIdx = periodLabels.length - 1;

  return {
    ...ECHART_BASE,
    ...motion,
    grid: { left: 48, right: 56, top: 48, bottom: 36, containLabel: true },
    tooltip: {
      trigger: "axis",
      ...tooltipStyle(),
      formatter: (params: unknown) => {
        const items = Array.isArray(params) ? params : [params];
        if (!items.length) return "";
        const axis = (items[0] as { axisValueLabel?: string; axisValue?: string }).axisValueLabel
          ?? (items[0] as { axisValue?: string }).axisValue
          ?? "";
        const lines = [`<strong>${axis}</strong>`];
        for (const raw of items) {
          const p = raw as { seriesName?: string; value?: number; color?: string };
          const name = p.seriesName ?? "";
          const val = Number(p.value ?? 0);
          const isPct = name === wonPctLabel;
          const text = isPct ? formatPct(val) : formatNumber(val);
          lines.push(
            `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${String(p.color ?? "#fff")};margin-right:6px"></span>${name}: ${text}`,
          );
        }
        return lines.join("<br/>");
      },
    },
    legend: {
      ...legendStyle(),
      data: [createdLabel, closedLabel, targetLabel, wonPctLabel],
    },
    xAxis: {
      type: "category",
      data: periodLabels,
      boundaryGap: false,
      ...axisStyle(),
      axisLabel: { color: QCT_COLORS.textLight, fontWeight: 600 },
    },
    yAxis: [
      {
        type: "value",
        min: 0,
        max: leftMax,
        ...axisStyle(),
        splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
      },
      {
        type: "value",
        min: 0,
        max: rightMax,
        axisLabel: {
          color: QCT_COLORS.text,
          formatter: (v: number) => `${formatNumber(v)}%`,
        },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: createdLabel,
        type: "line",
        data: owner.created,
        smooth: 0.25,
        symbol: "circle",
        symbolSize: 8,
        lineStyle: { width: 2.5, color: CREATED_LINE },
        itemStyle: { color: CREATED_LINE },
        yAxisIndex: 0,
        label: {
          show: true,
          position: "right",
          color: "#ffffff",
          fontSize: 11,
          fontWeight: 600,
          formatter: (p: { dataIndex?: number; value?: number }) =>
            p.dataIndex === lastIdx ? formatNumber(Number(p.value ?? 0)) : "",
        },
        z: 3,
      },
      {
        name: closedLabel,
        type: "line",
        data: owner.closed,
        smooth: 0.25,
        symbol: "circle",
        symbolSize: 8,
        lineStyle: { width: 2.5, color: CLOSED_LINE },
        itemStyle: { color: CLOSED_LINE },
        yAxisIndex: 0,
        label: {
          show: true,
          position: "right",
          color: CLOSED_LINE,
          fontSize: 11,
          fontWeight: 600,
          formatter: (p: { dataIndex?: number; value?: number }) =>
            p.dataIndex === lastIdx ? formatNumber(Number(p.value ?? 0)) : "",
        },
        z: 4,
      },
      {
        name: targetLabel,
        type: "line",
        data: periodLabels.map(() => targetPerOwner),
        symbol: "none",
        lineStyle: { width: 2, type: "dashed", color: TARGET_RED },
        itemStyle: { color: TARGET_RED },
        yAxisIndex: 0,
        emphasis: { disabled: true },
        z: 2,
      },
      {
        name: wonPctLabel,
        type: "line",
        data: wonPct,
        smooth: false,
        symbol: "circle",
        symbolSize: 8,
        itemStyle: {
          color: WON_PCT_GREEN,
          borderColor: WON_PCT_GREEN,
          borderWidth: 2,
        },
        lineStyle: { color: WON_PCT_GREEN, width: 2.5 },
        yAxisIndex: 1,
        label: {
          show: true,
          position: "top",
          distance: 6,
          formatter: (p: { value?: unknown }) => {
            const n = typeof p.value === "number" ? p.value : Number(p.value);
            return Number.isFinite(n) ? formatPct(n) : "";
          },
          fontSize: 11,
          fontWeight: 600,
          color: WON_PCT_GREEN,
        },
        z: 5,
      },
    ],
  };
}
