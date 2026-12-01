import type { EChartsOption } from "echarts";
import type { FinanceChartPalette } from "@/features/finance/charts/options";
import {
  bdmGroupedBarOption,
  CUSTOMER_GROWTH_LEGEND,
  customerBlHeatmapOption,
  warehouseBillingMonthlyOption,
  ytdBlHeatmapOption,
  ytdMonthlyTotalOption,
  type YtdBlHeatmapView,
} from "@/features/finance/charts/options";
import type { FinanceDashboard } from "@/types/finance";
import { compactUsd } from "@/features/finance/model/format";

export { CUSTOMER_GROWTH_LEGEND };
export type { YtdBlHeatmapView };

function token(name: string, fallback: string): string {
  if (typeof document === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

export const BDM_PASTELS = [
  "#E7C76A",
  "#8ECAE6",
  "#95D5B2",
  "#F2A7A0",
  "#CDB4DB",
  "#F6C48A",
  "#A8DADC",
  "#BDE0FE",
  "#F2B5C8",
  "#C9D6B8",
] as const;

export function cabinaFinancePalette(): FinanceChartPalette {
  return {
    invoicedBar: "#1C1B19",
    forecastBar: "#C9C3B5",
    barLabel: "#FFFFFF",
    trend: "#2563EB",
    compliance: "#FDD402",
    receiving: token("--y", "#fdd402"),
    storage: token("--chart-trend", "#5f6b85"),
    outbound: token("--chart-compare", "#3a3f47"),
    pallets: token("--pos", "#13834a"),
    bdm: BDM_PASTELS,
    seriesLabel: "#1C1B19",
    heatmapByCompliance: true,
  };
}

function frame(option: EChartsOption): EChartsOption {
  const grid = option.grid && !Array.isArray(option.grid) ? option.grid : {};
  const hideLegend = { show: false };
  const category = (axis: object) => ({
    ...axis,
    axisLine: { show: false },
    axisTick: { show: false },
    splitLine: { show: false },
  });
  const value = (axis: object, guides: boolean) => ({
    ...axis,
    axisLine: { show: false },
    axisTick: { show: false },
    splitLine: guides ? { show: true, lineStyle: { color: token("--b1", "#e4e6ea") } } : { show: false },
  });

  const xAxis = option.xAxis;
  const yAxis = option.yAxis;
  return {
    ...option,
    legend: hideLegend,
    grid: { ...grid, bottom: option.visualMap != null ? 96 : 28 },
    xAxis: Array.isArray(xAxis) ? xAxis.map((axis) => category(axis as object)) : xAxis ? category(xAxis as object) : xAxis,
    yAxis: Array.isArray(yAxis)
      ? yAxis.map((axis, index) => value(axis as object, index === 0))
      : yAxis
        ? value(yAxis as object, true)
        : yAxis,
    tooltip: {
      ...(typeof option.tooltip === "object" && option.tooltip ? option.tooltip : {}),
      backgroundColor: token("--s1", "#ffffff"),
      borderColor: token("--b1", "#e4e6ea"),
      textStyle: { color: token("--t1", "#0e1013") },
    },
  };
}

export function cabinaMonthlyOption(chart: NonNullable<FinanceDashboard["ytdMonthlyTotal"]>): EChartsOption {
  const option = frame(ytdMonthlyTotalOption(chart, cabinaFinancePalette()));
  const series = (Array.isArray(option.series) ? option.series : []) as Array<{ name?: string; label?: object }>;
  const compliance = series.find((item) => item.name === "Compliance %");
  if (compliance?.label) {
    compliance.label = {
      ...compliance.label,
      fontSize: 13,
      fontWeight: 700,
      color: "#0E1013",
      textBorderColor: "#FFFFFF",
      textBorderWidth: 3,
    };
  }
  const yAxis = option.yAxis;
  if (Array.isArray(yAxis) && yAxis[0] && typeof yAxis[0] === "object") {
    const axis = yAxis[0] as { axisLabel?: { formatter?: (value: string | number) => string } };
    axis.axisLabel = { formatter: (value) => compactUsd(Number(value)) };
  }
  return option;
}

export function cabinaBlHeatmapOption(
  chart: NonNullable<FinanceDashboard["ytdBlHeatmap"]>,
  view: YtdBlHeatmapView,
): EChartsOption {
  return frame(ytdBlHeatmapOption(chart, cabinaFinancePalette(), view));
}

export function cabinaCustomerHeatmapOption(
  chart: NonNullable<FinanceDashboard["customerBlHeatmap"]>,
): EChartsOption {
  return frame(customerBlHeatmapOption(chart, cabinaFinancePalette()));
}

export function cabinaWarehouseBillingOption(
  chart: NonNullable<NonNullable<FinanceDashboard["warehouseBilling"]>["ytdMonthly"]>,
): EChartsOption {
  const palette = cabinaFinancePalette();
  const option = frame(
    warehouseBillingMonthlyOption(chart, {
      ...palette,
      receiving: "#D9A800",
      storage: "#8D887D",
      outbound: "#1C1B19",
      pallets: "#1F6F4A",
    }),
  );
  const names = ["USD", "Pallets"];
  if (Array.isArray(option.yAxis)) {
    option.yAxis.forEach((axis, index) => {
      if (!axis || typeof axis !== "object") return;
      Object.assign(axis, {
        name: names[index] ?? "",
        nameLocation: "middle",
        nameRotate: index === 0 ? 90 : -90,
        nameGap: 44,
        nameTextStyle: { color: "#0E1013", fontSize: 12, fontWeight: 600 },
      });
    });
  }
  const grid = option.grid && !Array.isArray(option.grid) ? option.grid : {};
  option.grid = { ...grid, left: 58, right: 68, top: 16 };
  return option;
}

export function cabinaBdmOption(
  chart: NonNullable<FinanceDashboard["commercialYtdGrouped"]>,
  yAxisName: string,
  showCustomerCounts: boolean,
): EChartsOption {
  const option = frame(bdmGroupedBarOption(chart, yAxisName, showCustomerCounts, cabinaFinancePalette()));
  if (option.yAxis && !Array.isArray(option.yAxis)) {
    (option.yAxis as { name?: string }).name = "";
  }
  const grid = option.grid && !Array.isArray(option.grid) ? option.grid : {};
  option.grid = { ...grid, top: 36 };
  return option;
}
