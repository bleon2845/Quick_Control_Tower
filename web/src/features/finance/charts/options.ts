import type { EChartsOption } from "echarts";
import type { CallbackDataParams } from "echarts/types/dist/shared";
import { SERIES_COLORS } from "@/shared/ui/charts/theme";
import type { FinanceDashboard } from "@/types/finance";

export type FinanceChartPalette = {
  invoicedBar: string;
  forecastBar: string;
  barLabel: string;
  trend: string;
  compliance: string;
  receiving: string;
  storage: string;
  outbound: string;
  pallets: string;
  bdm: readonly string[];
  seriesLabel: string;
  heatmapByCompliance: boolean;
};

export const SERIES_FINANCE_PALETTE: FinanceChartPalette = {
  invoicedBar: SERIES_COLORS.ink,
  forecastBar: SERIES_COLORS.neutral,
  barLabel: SERIES_COLORS.surface,
  trend: SERIES_COLORS.ink3,
  compliance: SERIES_COLORS.compliance,
  receiving: SERIES_COLORS.gold,
  storage: SERIES_COLORS.ink3,
  outbound: SERIES_COLORS.ink,
  pallets: SERIES_COLORS.pos,
  bdm: [...SERIES_COLORS.series, SERIES_COLORS.compliance],
  seriesLabel: SERIES_COLORS.ink2,
  heatmapByCompliance: true,
};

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
  palette?: FinanceChartPalette,
): EChartsOption {
  const barData = chart.invoiced.map((v, i) =>
    chart.forecast[i] != null ? chart.forecast[i] : v,
  );
  const invoicedBar = palette?.invoicedBar ?? SERIES_COLORS.ink;
  const forecastBar = palette?.forecastBar ?? SERIES_COLORS.neutral;
  const barLabel = palette?.barLabel ?? SERIES_COLORS.labelOnDark;
  const trendColor = palette?.trend ?? SERIES_COLORS.ink3;
  const complianceColor = palette?.compliance ?? SERIES_COLORS.compliance;
  const barColors = chart.invoiced.map((_, i) =>
    chart.forecast[i] != null ? forecastBar : invoicedBar,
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
          fontSize: 13,
          color: barLabel,
        },
      },
      {
        name: "Trend",
        type: "line",
        data: chart.trend,
        lineStyle: { color: trendColor, type: "dashed" },
        showSymbol: true,
        symbolSize: 4,
      },
      {
        name: "Compliance %",
        type: "line",
        yAxisIndex: 1,
        data: chart.compliancePct,
        lineStyle: { color: complianceColor },
        itemStyle: { color: complianceColor },
        label: {
          show: true,
          position: "top",
          formatter: (p) => pctLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 10,
          color: complianceColor,
        },
      },
    ],
  };
}

export type YtdBlHeatmapView = "summary" | "clients";

function heatmapAmountLabel(amount: number): string {
  return Math.round(amount).toLocaleString("en-US");
}

function heatmapPctLabel(pct: number | null | undefined): string | null {
  if (pct == null || Number.isNaN(pct)) return null;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(1)}%`;
}

function heatmapTwoLineLabel(primary: string, secondary: string | null): string {
  return secondary ? `${primary}\n(${secondary.replace(/[()]/g, "")})` : primary;
}

type HeatmapPiece = {
  lt?: number;
  gte?: number;
  color: string;
  label: string;
};

function heatmapPiecewiseVisualMap(
  pieces: HeatmapPiece[],
): NonNullable<EChartsOption["visualMap"]> {
  return {
    type: "piecewise",
    pieces,
    calculable: false,
    orient: "horizontal",
    left: "center",
    bottom: 4,
    itemWidth: 14,
    itemHeight: 10,
    textStyle: { color: SERIES_COLORS.ink2, fontSize: 10 },
  };
}

function heatmapChartOption(args: {
  months: string[];
  blLabels: string[];
  data: [number, number, number][];
  tooltip: (xi: number, yi: number) => string;
  label: (xi: number, yi: number) => string;
  visualMap: NonNullable<EChartsOption["visualMap"]>;
  gridLeft?: number;
  yAxisInverse?: boolean;
}): EChartsOption {
  return {
    tooltip: {
      position: "top",
      formatter: (p: unknown) => {
        const params = p as { value?: [number, number, number] };
        const tuple = params.value;
        if (!tuple) return "";
        const [xi, yi] = tuple;
        return args.tooltip(xi, yi);
      },
    },
    grid: { left: args.gridLeft ?? 100, right: 24, top: 32, bottom: 88 },
    xAxis: {
      type: "category",
      data: args.months,
      splitArea: { show: true },
      axisTick: { alignWithLabel: true },
    },
    yAxis: {
      type: "category",
      data: args.blLabels,
      splitArea: { show: true },
      inverse: Boolean(args.yAxisInverse),
    },
    visualMap: args.visualMap,
    series: [
      {
        type: "heatmap",
        data: args.data,
        itemStyle: { borderColor: SERIES_COLORS.surface, borderWidth: 2 },
        label: {
          show: true,
          formatter: (p: CallbackDataParams) => {
            const tuple = p.value as [number, number, number] | undefined;
            if (!tuple) return "";
            const [xi, yi] = tuple;
            return args.label(xi, yi);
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

const COMPLIANCE_STATUS_PIECES = [
  { gte: -2.5, lt: -1.5, color: SERIES_COLORS.surface, label: "—" },
  { gte: -1.5, lt: -0.5, color: SERIES_COLORS.negBg, label: "< 90%" },
  { gte: -0.5, lt: 0.5, color: SERIES_COLORS.midBg, label: "≥ 90%" },
  { gte: 0.5, color: SERIES_COLORS.posBg, label: "≥ 100%" },
];

const GROWTH_STATUS_PIECES = [
  { gte: -2.5, lt: -1.5, color: SERIES_COLORS.surface, label: "—" },
  { gte: -1.5, lt: -0.5, color: SERIES_COLORS.negBg, label: "< 0%" },
  { gte: -0.5, lt: 0.5, color: SERIES_COLORS.neutralBg, label: "0%" },
  { gte: 0.5, color: SERIES_COLORS.posBg, label: "> 0%" },
];

function complianceVisual(status: string | null | undefined): number {
  if (status === "positive") return 1;
  if (status === "warning") return 0;
  if (status === "negative") return -1;
  return -2;
}

function growthVisual(status: string | null | undefined): number {
  if (status === "positive") return 1;
  if (status === "negative") return -1;
  if (status === "neutral") return 0;
  return -2;
}

export function ytdBlHeatmapOption(
  chart: NonNullable<FinanceDashboard["ytdBlHeatmap"]>,
  palette?: FinanceChartPalette,
  view: YtdBlHeatmapView = "summary",
): EChartsOption {
  const pctMatrix = chart.pctValues ?? chart.values.map((row) => row.map(() => null));
  const customerMatrix =
    chart.customerCounts ?? chart.values.map((row) => row.map(() => 0));
  const avgMatrix =
    chart.avgRevenue ?? chart.values.map((row) => row.map(() => null));
  const byCompliance = Boolean(palette?.heatmapByCompliance);
  const clientsView = view === "clients";
  const complianceMatrix = chart.complianceStatus;

  const data: [number, number, number][] = [];
  chart.values.forEach((row, yi) => {
    row.forEach((amount, xi) => {
      const visual = byCompliance ? complianceVisual(complianceMatrix?.[yi]?.[xi]) : amount;
      data.push([xi, yi, visual]);
    });
  });

  const maxVal = Math.max(...chart.values.flatMap((row) => row), 1);

  return heatmapChartOption({
    months: chart.months,
    blLabels: chart.blLabels,
    data,
    visualMap: byCompliance
      ? heatmapPiecewiseVisualMap(COMPLIANCE_STATUS_PIECES)
      : {
          min: 0,
          max: maxVal,
          calculable: false,
          orient: "horizontal",
          left: "center",
          bottom: 4,
          itemWidth: 14,
          itemHeight: 10,
          textStyle: { color: SERIES_COLORS.ink2, fontSize: 10 },
          inRange: { color: [...SERIES_COLORS.map] },
        },
    tooltip: (xi, yi) => {
      const amount = chart.values[yi]?.[xi];
      if (amount == null) return "";
      const header = `${chart.blLabels[yi]}<br/>${chart.months[xi]}`;
      if (clientsView) {
        const customers = customerMatrix[yi]?.[xi] ?? 0;
        const avg = avgMatrix[yi]?.[xi];
        const avgLine =
          avg != null && Number.isFinite(avg)
            ? `<br/>Avg. revenue / customer: $${heatmapAmountLabel(avg)}`
            : "";
        return `${header}<br/>Customers: ${customers}${avgLine}`;
      }
      const pct = pctMatrix[yi]?.[xi];
      const pctLine =
        pct != null && !Number.isNaN(pct)
          ? `<br/>Budget compliance: ${pct.toFixed(1)}%`
          : "";
      return `${header}: $${heatmapAmountLabel(amount)}${pctLine}`;
    },
    label: (xi, yi) => {
      if (clientsView) {
        const customers = customerMatrix[yi]?.[xi] ?? 0;
        const avg = avgMatrix[yi]?.[xi];
        const avgLabel =
          avg != null && Number.isFinite(avg) ? `$${heatmapAmountLabel(avg)}` : null;
        return heatmapTwoLineLabel(String(customers), avgLabel);
      }
      const amount = chart.values[yi]?.[xi];
      if (amount == null) return "";
      const pct = pctMatrix[yi]?.[xi];
      const pctText =
        pct != null && !Number.isNaN(pct) ? `${pct.toFixed(1)}%` : null;
      return heatmapTwoLineLabel(heatmapAmountLabel(amount), pctText);
    },
  });
}

export function customerBlHeatmapOption(
  chart: NonNullable<FinanceDashboard["customerBlHeatmap"]>,
  _palette?: FinanceChartPalette,
): EChartsOption {
  const growthMatrix = chart.growthPctValues ?? chart.values.map((row) => row.map(() => null));
  const statusMatrix = chart.growthStatusValues;
  const data: [number, number, number][] = [];
  chart.values.forEach((row, yi) => {
    row.forEach((_count, xi) => {
      data.push([xi, yi, growthVisual(statusMatrix?.[yi]?.[xi])]);
    });
  });

  return heatmapChartOption({
    months: chart.months,
    blLabels: chart.blLabels,
    data,
    gridLeft: 128,
    yAxisInverse: true,
    visualMap: heatmapPiecewiseVisualMap(GROWTH_STATUS_PIECES),
    tooltip: (xi, yi) => {
      const count = chart.values[yi]?.[xi];
      if (count == null) return "";
      const growthText = heatmapPctLabel(growthMatrix[yi]?.[xi]);
      const growthLine = growthText ? `<br/>MoM growth: ${growthText}` : "";
      return `${chart.blLabels[yi]}<br/>${chart.months[xi]}: ${count} customers${growthLine}`;
    },
    label: (xi, yi) => {
      const count = chart.values[yi]?.[xi];
      if (count == null) return "";
      const growthText = heatmapPctLabel(growthMatrix[yi]?.[xi]);
      return heatmapTwoLineLabel(String(count), growthText);
    },
  });
}

export function bdmGroupedBarOption(
  chart: NonNullable<FinanceDashboard["commercialYtdGrouped"]>,
  yAxisName: string,
  showCustomerCounts = false,
  palette?: FinanceChartPalette,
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
    series: chart.series.map((s, seriesIndex) => ({
      name: s.name,
      type: "bar" as const,
      data: s.data,
      itemStyle: {
        color: palette ? palette.bdm[seriesIndex % palette.bdm.length] : s.color,
      },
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
            color: palette?.seriesLabel ?? SERIES_COLORS.labelOutside,
          }
        : {
            show: true,
            position: "top" as const,
            formatter: "{c}K",
            fontSize: 10,
            color: palette?.seriesLabel ?? SERIES_COLORS.labelOutside,
          },
    })),
  };
}

export function quotesWonHistoryOption(
  chart: NonNullable<FinanceDashboard["quotesWonHistory"]>,
): EChartsOption {
  const counts = chart.quoteCount.map((v) => Number(v));
  const trend = chart.trend ?? [];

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
        itemStyle: { color: SERIES_COLORS.ink },
        label: {
          show: true,
          position: "insideBottom",
          verticalAlign: "bottom",
          formatter: (p) =>
            p.value != null ? Math.round(Number(p.value)).toLocaleString() : "",
          fontSize: 13,
          color: SERIES_COLORS.labelOnDark,
        },
      },
      {
        name: "Trend",
        type: "line",
        data: trend,
        lineStyle: { color: SERIES_COLORS.ink3, type: "dashed" },
        showSymbol: true,
        symbolSize: 4,
      },
      {
        name: "Invoice value",
        type: "line",
        yAxisIndex: 1,
        data: chart.invoiceValue,
        lineStyle: { color: SERIES_COLORS.gold },
        itemStyle: { color: SERIES_COLORS.gold },
        label: {
          show: true,
          position: "top",
          formatter: (p) => compactUsdLabel(typeof p.value === "number" ? p.value : null),
          fontSize: 10,
          color: SERIES_COLORS.labelOutside,
        },
      },
    ],
  };
}

function formatPalletsLabel(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "";
  return Number(value).toLocaleString(undefined, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

function warehouseBillingTooltipFormatter(params: unknown): string {
  const items = (Array.isArray(params) ? params : [params]) as Array<
    CallbackDataParams & { axisValue?: string }
  >;
  if (!items.length) return "";
  const header = String(items[0].axisValue ?? "");
  const lines = items.map((p) => {
    const val = typeof p.value === "number" ? p.value : null;
    if (p.seriesName === "Pallets") {
      return `${p.marker ?? ""}${p.seriesName}: ${formatPalletsLabel(val)}`;
    }
    return `${p.marker ?? ""}${p.seriesName}: ${formatTooltipUsd(val)}`;
  });
  return `${header}<br/>${lines.join("<br/>")}`;
}

export function warehouseBillingMonthlyOption(
  chart: NonNullable<NonNullable<FinanceDashboard["warehouseBilling"]>["ytdMonthly"]>,
  palette?: FinanceChartPalette,
): EChartsOption {
  const receiving = chart.receivingBilled ?? chart.billed;
  const storage = chart.storageBilled ?? chart.months.map(() => 0);
  const outbound = chart.outboundBilled ?? chart.months.map(() => 0);
  return {
    tooltip: { trigger: "axis", formatter: warehouseBillingTooltipFormatter },
    legend: { data: ["Receiving", "Storage", "Outbound", "Pallets"], bottom: 0 },
    grid: { left: 48, right: 48, top: 32, bottom: 56 },
    xAxis: {
      type: "category",
      data: chart.months,
      axisTick: { alignWithLabel: true },
    },
    yAxis: [
      { type: "value", name: "USD" },
      { type: "value", name: "Pallets" },
    ],
    series: [
      {
        name: "Receiving",
        type: "bar",
        stack: "billed",
        barWidth: "52%",
        data: receiving,
        itemStyle: { color: palette?.receiving ?? SERIES_COLORS.gold },
      },
      {
        name: "Storage",
        type: "bar",
        stack: "billed",
        barWidth: "52%",
        data: storage,
        itemStyle: { color: palette?.storage ?? SERIES_COLORS.ink3 },
      },
      {
        name: "Outbound",
        type: "bar",
        stack: "billed",
        barWidth: "52%",
        data: outbound,
        itemStyle: { color: palette?.outbound ?? SERIES_COLORS.ink },
      },
      {
        name: "Pallets",
        type: "line",
        yAxisIndex: 1,
        data: chart.pallets,
        lineStyle: { color: palette?.pallets ?? SERIES_COLORS.pos },
        itemStyle: { color: palette?.pallets ?? SERIES_COLORS.pos },
        showSymbol: true,
        symbolSize: 6,
        label: {
          show: true,
          position: "top",
          formatter: (p) =>
            typeof p.value === "number" ? formatPalletsLabel(p.value) : "",
          fontSize: 10,
          color: palette?.pallets ?? SERIES_COLORS.pos,
        },
      },
    ],
  };
}
