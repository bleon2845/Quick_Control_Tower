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
import { QCT_COLORS } from "./theme";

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

let themeRegistered = false;

export function ensureQctTheme() {
  if (themeRegistered) return;
  echarts.registerTheme("qct", QCT_ECHARTS_THEME);
  themeRegistered = true;
}

export { echarts };
export const QCT_CHART_THEME = "qct";

/** Disable animation on large datasets for smoother filter updates. */
export function chartMotion(dataPointCount: number): { animation: boolean; animationDuration?: number } {
  if (dataPointCount > 24) return { animation: false };
  return { animation: true, animationDuration: 280 };
}
