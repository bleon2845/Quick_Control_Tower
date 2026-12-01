"use client";

import type { EChartsOption } from "echarts";
import type { CallbackDataParams } from "echarts/types/dist/shared";
import type {
  CommercialBusinessLineHeatmap,
  CommercialDealsCreatedChart,
  CommercialMonthlyManagementOwner,
  CommercialPipelineRow,
} from "@/types/commercial";
import {
  SERIES_COLORS,
  ECHART_BASE,
  axisStyle,
  tooltipStyle,
  legendStyle,
  seriesColor,
} from "@/shared/ui/charts/theme";
import { chartMotion } from "@/shared/ui/charts/echartsCore";
import { formatNumber, formatPct } from "@/lib/kpiFormat";

const TOTAL_DOT = SERIES_COLORS.neutral;
const WON_DOT = SERIES_COLORS.gold;

function moneyCompact(n: number): string {
  if (!Number.isFinite(n)) return "$0";
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `$${formatNumber(Math.round(n / 1000))}k`;
  return `$${formatNumber(Math.round(n))}`;
}

function rowTotalAmount(r: CommercialPipelineRow): number | null {
  return typeof r.totalAmount === "number" && Number.isFinite(r.totalAmount) ? r.totalAmount : null;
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
  const maxAmt = Math.max(
    0,
    ...ordered.flatMap((r) => {
      const total = rowTotalAmount(r);
      return total == null ? [rowWonAmount(r)] : [total, rowWonAmount(r)];
    }),
  );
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
        const totalAmount = rowTotalAmount(r);
        return [
          `<strong>${r.ownerName}</strong>`,
          `Total: ${totalAmount == null ? "—" : `$${formatNumber(Math.round(totalAmount))}`} (${rowTotalDeals(r)})`,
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
        color: SERIES_COLORS.ink2,
        formatter: (v: number) => moneyCompact(v),
      },
      splitLine: { lineStyle: { color: SERIES_COLORS.ruleSoft, type: "dashed" } },
    },
    yAxis: {
      type: "category",
      data: categories,
      ...axisStyle(),
      axisLabel: {
        color: SERIES_COLORS.ink,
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
          name: { color: SERIES_COLORS.ink, fontWeight: 600, fontSize: 11, lineHeight: 16 },
          sub: { color: SERIES_COLORS.ink3, fontSize: 10, lineHeight: 14, fontWeight: 400 },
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
          const hasTotal = Number.isFinite(totalVal);
          const hasWon = Number.isFinite(wonVal);
          const totalPt = hasTotal ? api.coord([totalVal, cat]) : null;
          const wonPt = hasWon ? api.coord([wonVal, cat]) : null;
          const children: Array<Record<string, unknown>> = [];
          if (totalPt && wonPt) {
            children.push({
              type: "line",
              shape: { x1: totalPt[0], y1: totalPt[1], x2: wonPt[0], y2: wonPt[1] },
              style: { stroke: SERIES_COLORS.rule, lineWidth: 2 },
              silent: true,
            });
          }
          if (totalPt) {
            children.push({
              type: "circle",
              shape: { cx: totalPt[0], cy: totalPt[1], r: 7 },
              style: { fill: TOTAL_DOT },
            });
          }
          if (wonPt) {
            children.push({
              type: "circle",
              shape: { cx: wonPt[0], cy: wonPt[1], r: 7 },
              style: { fill: WON_DOT },
            });
          }
          if (totalPt) {
            children.push({
              type: "text",
              style: {
                text: `$${formatNumber(Math.round(totalVal))}`,
                x: totalPt[0],
                y: totalPt[1] - 14,
                fill: SERIES_COLORS.ink,
                font: "10px Inter, sans-serif",
                align: "center",
                verticalAlign: "bottom",
              },
              silent: true,
            });
          }
          if (wonPt) {
            children.push({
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
            });
          }
          return { type: "group", children };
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
  labels?: { teamCompliance: string; avgRepCompliance: string },
): Record<string, unknown> | null {
  if (!chart.periods.length) return null;

  const motion = chartMotion(chart.periods.length);
  const showBarLabels = chart.periods.length <= 24;
  const targetColor = SERIES_COLORS.neg;
  const complianceColor = SERIES_COLORS.compliance;
  const complianceLabel =
    mode === "detail" ? (labels?.avgRepCompliance ?? "") : (labels?.teamCompliance ?? "");
  const compliancePoints =
    (mode === "detail" ? chart.avgRepCompliancePct : chart.teamCompliancePct) ?? null;
  const wonPoints = chart.wonPct ?? null;
  const targetRaw = mode === "detail" ? chart.targetPerOwner : chart.target;
  const targetValue = typeof targetRaw === "number" && Number.isFinite(targetRaw) ? targetRaw : null;
  const pctForAxis = [...(wonPoints ?? []), ...(compliancePoints ?? [])].filter(
    (value): value is number => typeof value === "number" && Number.isFinite(value),
  );

  if (mode === "detail") {
    const maxBar = Math.max(0, ...chart.series.flatMap((s) => s.data.map(Number)));
    const { leftMax, rightMax } = targetValue != null
      ? alignedAxisMax(targetValue, pctForAxis, maxBar)
      : axisWithoutTarget(pctForAxis, maxBar);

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
          ...(targetValue != null ? [`Target (${targetValue})`] : []),
          ...(compliancePoints ? [complianceLabel] : []),
          ...(wonPoints ? ["% Won"] : []),
        ],
      },
      xAxis: {
        type: "category",
        data: chart.periods,
        ...axisStyle(),
        axisLabel: {
          color: SERIES_COLORS.ink2,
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
          axisLabel: { color: SERIES_COLORS.ink2, formatter: "{value}%" },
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
        ...(targetValue != null ? [targetLineSeries(targetValue, chart.periods.length, targetColor)] : []),
        ...(compliancePoints ? [complianceLineSeries(compliancePoints, complianceColor, complianceLabel)] : []),
        ...(wonPoints ? [wonLineSeries(wonPoints)] : []),
      ],
    };
  }

  const maxBar = Math.max(0, ...chart.totalDeals);
  const { leftMax, rightMax } = targetValue != null
    ? alignedAxisMax(targetValue, pctForAxis, maxBar)
    : axisWithoutTarget(pctForAxis, maxBar);

  return {
    ...ECHART_BASE,
    ...motion,
    grid: { ...ECHART_BASE.grid, bottom: 48, top: 48, right: 56 },
    tooltip: { trigger: "axis", ...tooltipStyle() },
    legend: {
      ...legendStyle(),
      data: [
        "Deals Created",
        ...(targetValue != null ? [`Target (${targetValue})`] : []),
        ...(compliancePoints ? [complianceLabel] : []),
        ...(wonPoints ? ["% Won"] : []),
      ],
    },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axisStyle(),
      axisLabel: {
        color: SERIES_COLORS.ink2,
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
        axisLabel: { color: SERIES_COLORS.ink2, formatter: "{value}%" },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: "Deals Created",
        type: "bar",
        data: chart.totalDeals,
        itemStyle: { color: SERIES_COLORS.ink },
        label: showBarLabels ? barCountLabel() : { show: false },
        yAxisIndex: 0,
        z: 1,
      },
      ...(targetValue != null ? [targetLineSeries(targetValue, chart.periods.length, targetColor)] : []),
      ...(compliancePoints ? [complianceLineSeries(compliancePoints, complianceColor, complianceLabel)] : []),
      ...(wonPoints ? [wonLineSeries(wonPoints)] : []),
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
      textStyle: { color: SERIES_COLORS.ink2 },
    },
    grid: { left: 48, right: 24, top: 32, bottom: 56, containLabel: true },
    xAxis: {
      type: "category",
      data: chart.periods,
      ...axis,
      axisLabel: { color: SERIES_COLORS.ink2, rotate: chart.periods.length > 12 ? 45 : 0 },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      name: "Deals",
      nameTextStyle: { color: SERIES_COLORS.ink3 },
      axisLabel: { color: SERIES_COLORS.ink2 },
      splitLine: { lineStyle: { color: SERIES_COLORS.ruleSoft, type: "dashed" } },
    },
    series: chart.series.map((s, idx) => ({
      name: s.name,
      type: "bar",
      data: s.data,
      barMaxWidth: 28,
      itemStyle: { color: seriesColor(idx) },
      label: {
        show: chart.periods.length <= 24,
        position: "top",
        color: SERIES_COLORS.labelOutside,
        fontSize: 10,
        fontFamily: "Inter",
      },
      ...motion,
    })),
  };
}

/** Target T maps to 100% on the right axis. */
function axisWithoutTarget(pctSeries: number[], maxBar: number): { leftMax: number; rightMax: number } {
  const peakPct = Math.max(100, ...pctSeries.map((value) => Number(value) || 0), 0);
  const rightMax = Math.max(100, Math.ceil(peakPct / 10) * 10);
  return { leftMax: Math.max(maxBar, 1), rightMax };
}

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
    color: SERIES_COLORS.labelOnDark,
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

function complianceLineSeries(compliance: Array<number | null>, color: string, name: string) {
  return {
    name,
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
      color: SERIES_COLORS.pos,
      borderColor: SERIES_COLORS.pos,
      borderWidth: 2,
    },
    lineStyle: { color: SERIES_COLORS.pos, width: 2 },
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
      color: SERIES_COLORS.ink,
    },
    yAxisIndex: 1,
    z: 3,
  };
}

function ownerBarColor(_preferred: string | undefined, idx: number): string {
  return seriesColor(idx);
}

const CREATED_LINE = SERIES_COLORS.neutral;
const CLOSED_LINE = SERIES_COLORS.gold;
const TARGET_RED = SERIES_COLORS.neg;
const WON_PCT_GREEN = SERIES_COLORS.pos;

/** Single commercial: monthly created vs closed (won) + target 20 + % Won. */
export function monthlyManagementOption(
  owner: CommercialMonthlyManagementOwner,
  periodLabels: string[],
  targetPerOwner?: number | null,
  labels?: { created: string; closed: string; target: string; wonPct: string },
): Record<string, unknown> | null {
  if (!periodLabels.length || !owner.created.length) return null;

  const createdLabel = labels?.created ?? "Deals creados";
  const closedLabel = labels?.closed ?? "Deals cerrados";
  const targetLabel = labels?.target ?? "Target";
  const wonPctLabel = labels?.wonPct ?? "% Won";
  const motion = chartMotion(periodLabels.length * 3);
  const wonPoints = owner.wonPct ?? null;
  const targetValue =
    typeof targetPerOwner === "number" && Number.isFinite(targetPerOwner) ? targetPerOwner : null;

  const maxBar = Math.max(
    targetValue ?? 0,
    ...owner.created.map(Number),
    ...owner.closed.map(Number),
  );
  const pctForAxis = wonPoints ?? [];
  const { leftMax, rightMax } = targetValue != null
    ? alignedAxisMax(targetValue, pctForAxis, maxBar)
    : axisWithoutTarget(pctForAxis, maxBar);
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
            `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${String(p.color ?? SERIES_COLORS.ink3)};margin-right:6px"></span>${name}: ${text}`,
          );
        }
        return lines.join("<br/>");
      },
    },
    legend: {
      ...legendStyle(),
      data: [
        createdLabel,
        closedLabel,
        ...(targetValue != null ? [targetLabel] : []),
        ...(wonPoints ? [wonPctLabel] : []),
      ],
    },
    xAxis: {
      type: "category",
      data: periodLabels,
      boundaryGap: false,
      ...axisStyle(),
      axisLabel: { color: SERIES_COLORS.ink, fontWeight: 600 },
    },
    yAxis: [
      {
        type: "value",
        min: 0,
        max: leftMax,
        ...axisStyle(),
        splitLine: { lineStyle: { color: SERIES_COLORS.ruleSoft, type: "dashed" } },
      },
      {
        type: "value",
        min: 0,
        max: rightMax,
        axisLabel: {
          color: SERIES_COLORS.ink2,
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
          color: SERIES_COLORS.ink,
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
      ...(targetValue != null
        ? [
            {
        name: targetLabel,
        type: "line",
        data: periodLabels.map(() => targetValue),
        symbol: "none",
        lineStyle: { width: 2, type: "dashed", color: TARGET_RED },
        itemStyle: { color: TARGET_RED },
        yAxisIndex: 0,
        emphasis: { disabled: true },
        z: 2,
      },
          ]
        : []),
      ...(wonPoints
        ? [
      {
        name: wonPctLabel,
        type: "line",
        data: wonPoints,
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
          ]
        : []),
    ],
  };
}

function heatmapAmountLabel(amount: number): string {
  if (!Number.isFinite(amount) || amount === 0) return "$0";
  if (Math.abs(amount) >= 1_000_000) return `$${(amount / 1_000_000).toFixed(1)}M`;
  if (Math.abs(amount) >= 1_000) return `$${formatNumber(Math.round(amount / 1000))}k`;
  return `$${formatNumber(Math.round(amount))}`;
}

export function businessLineHeatmapOption(matrix: CommercialBusinessLineHeatmap): EChartsOption {
  const owners = matrix.owners ?? [];
  const bls = matrix.businessLines ?? [];
  const counts = matrix.counts ?? [];
  const amounts = matrix.amounts ?? [];
  const maxAmount = Math.max(
    1,
    ...amounts.flatMap((row) => row.map((v) => Number(v) || 0)),
  );
  const data: [number, number, number][] = [];
  owners.forEach((_, yi) => {
    bls.forEach((_, xi) => {
      const count = Number(counts[yi]?.[xi] ?? 0);
      const amount = Number(amounts[yi]?.[xi] ?? 0);
      const visual = count <= 0 && amount <= 0 ? -1 : (amount / maxAmount) * 100;
      data.push([xi, yi, visual]);
    });
  });

  return {
    tooltip: {
      ...tooltipStyle(),
      position: "top",
      formatter: (p: unknown) => {
        const tuple = (p as { value?: [number, number, number] }).value;
        if (!tuple) return "";
        const [xi, yi] = tuple;
        const count = Number(counts[yi]?.[xi] ?? 0);
        const amount = Number(amounts[yi]?.[xi] ?? 0);
        return `${owners[yi] ?? ""} · ${bls[xi] ?? ""}<br/>${formatNumber(count)} deals<br/>$${formatNumber(Math.round(amount))}`;
      },
    },
    grid: { left: 132, right: 24, top: 16, bottom: 88, containLabel: false },
    xAxis: {
      type: "category",
      data: bls,
      splitArea: { show: true },
      axisTick: { alignWithLabel: true },
      axisLabel: { color: SERIES_COLORS.ink2, fontSize: 10, fontWeight: 700 },
    },
    yAxis: {
      type: "category",
      data: owners,
      splitArea: { show: true },
      inverse: true,
      axisLabel: { color: SERIES_COLORS.ink, fontSize: 11, fontWeight: 600 },
    },
    visualMap: {
      type: "piecewise",
      pieces: [
        { lt: 0, color: SERIES_COLORS.neutralBg, label: "—" },
        { gte: 0, lt: 33, color: SERIES_COLORS.negBg, label: "< 33%" },
        { gte: 33, lt: 66, color: SERIES_COLORS.midBg, label: "33–66%" },
        { gte: 66, color: SERIES_COLORS.posBg, label: "≥ 66%" },
      ],
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 4,
      itemWidth: 14,
      itemHeight: 10,
      textStyle: { color: SERIES_COLORS.ink2, fontSize: 10 },
    },
    series: [
      {
        type: "heatmap",
        data,
        itemStyle: { borderColor: SERIES_COLORS.surface, borderWidth: 2 },
        label: {
          show: true,
          formatter: (p: CallbackDataParams) => {
            const tuple = p.value as [number, number, number] | undefined;
            if (!tuple) return "";
            const [xi, yi] = tuple;
            const count = Number(counts[yi]?.[xi] ?? 0);
            const amount = Number(amounts[yi]?.[xi] ?? 0);
            if (count <= 0 && amount <= 0) return "";
            return `${formatNumber(count)}\n(${heatmapAmountLabel(amount)})`;
          },
          fontSize: 10,
          lineHeight: 13,
          fontWeight: "bold",
          color: SERIES_COLORS.ink,
        },
        emphasis: { itemStyle: { shadowBlur: 6 } },
      },
    ],
  };
}
