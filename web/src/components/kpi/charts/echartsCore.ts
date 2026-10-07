/**
 * Tree-shaken ECharts core + QCT theme (register once).
 */
import * as echarts from "echarts/core";
import { BarChart, CustomChart, HeatmapChart, LineChart, MapChart, PieChart, ScatterChart } from "echarts/charts";
import {
  GeoComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  TitleComponent,
  DatasetComponent,
  VisualMapComponent,
  GraphicComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { LEDGER_COLORS, QCT_COLORS } from "./theme";

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  HeatmapChart,
  ScatterChart,
  CustomChart,
  MapChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  TitleComponent,
  DatasetComponent,
  VisualMapComponent,
  GraphicComponent,
  GeoComponent,
  CanvasRenderer,
]);

const QCT_ECHARTS_THEME = {
  color: [QCT_COLORS.yellow, QCT_COLORS.green, QCT_COLORS.yellowLight, QCT_COLORS.brown, QCT_COLORS.gray],
  backgroundColor: "transparent",
  textStyle: {
    color: QCT_COLORS.text,
    fontFamily: "Inter, system-ui, sans-serif",
  },
  title: {
    textStyle: { color: QCT_COLORS.textLight },
  },
  legend: {
    textStyle: { color: QCT_COLORS.text },
  },
  tooltip: {
    backgroundColor: "rgba(26,26,26,0.95)",
    borderColor: "rgba(253,212,2,0.3)",
    textStyle: { color: QCT_COLORS.textLight },
  },
  categoryAxis: {
    axisLine: { lineStyle: { color: QCT_COLORS.grid } },
    axisLabel: { color: QCT_COLORS.text },
    splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
  },
  valueAxis: {
    axisLine: { lineStyle: { color: QCT_COLORS.grid } },
    axisLabel: { color: QCT_COLORS.text },
    splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" } },
  },
};

const LEDGER_ECHARTS_THEME = {
  color: [...LEDGER_COLORS.series],
  backgroundColor: "transparent",
  textStyle: {
    color: LEDGER_COLORS.ink2,
    fontFamily: "Inter, system-ui, sans-serif",
  },
  title: {
    textStyle: { color: LEDGER_COLORS.ink },
  },
  legend: {
    textStyle: { color: LEDGER_COLORS.ink2 },
  },
  tooltip: {
    backgroundColor: LEDGER_COLORS.surface,
    borderColor: LEDGER_COLORS.rule,
    textStyle: { color: LEDGER_COLORS.ink },
  },
  categoryAxis: {
    axisLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft } },
    axisLabel: { color: LEDGER_COLORS.ink2 },
    splitLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft, type: "dashed" } },
  },
  valueAxis: {
    axisLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft } },
    axisLabel: { color: LEDGER_COLORS.ink2 },
    splitLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft, type: "dashed" } },
  },
};

let themeRegistered = false;

export function ensureQctTheme() {
  if (themeRegistered) return;
  echarts.registerTheme("qct", QCT_ECHARTS_THEME);
  echarts.registerTheme("qct-ledger", LEDGER_ECHARTS_THEME);
  themeRegistered = true;
}

export { echarts };
export const QCT_CHART_THEME = "qct";
export const QCT_LEDGER_CHART_THEME = "qct-ledger";

/** Disable animation on large datasets for smoother filter updates. */
export function chartMotion(dataPointCount: number): { animation: boolean; animationDuration?: number } {
  if (dataPointCount > 24) return { animation: false };
  return { animation: true, animationDuration: 280 };
}
