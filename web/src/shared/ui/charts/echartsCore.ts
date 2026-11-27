/**
 * Tree-shaken ECharts core + Quote theme (register once).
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
  MarkAreaComponent,
  MarkLineComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { SERIES_COLORS } from "./theme";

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
  MarkAreaComponent,
  MarkLineComponent,
  CanvasRenderer,
]);

const SERIES_ECHARTS_THEME = {
  color: [...SERIES_COLORS.series],
  backgroundColor: "transparent",
  textStyle: {
    color: SERIES_COLORS.ink2,
    fontFamily: "Inter, system-ui, sans-serif",
  },
  title: {
    textStyle: { color: SERIES_COLORS.ink },
  },
  legend: {
    textStyle: { color: SERIES_COLORS.ink2 },
  },
  tooltip: {
    backgroundColor: SERIES_COLORS.surface,
    borderColor: SERIES_COLORS.rule,
    textStyle: { color: SERIES_COLORS.ink },
  },
  categoryAxis: {
    axisLine: { lineStyle: { color: SERIES_COLORS.ruleSoft } },
    axisLabel: { color: SERIES_COLORS.ink2 },
    splitLine: { lineStyle: { color: SERIES_COLORS.ruleSoft, type: "dashed" } },
  },
  valueAxis: {
    axisLine: { lineStyle: { color: SERIES_COLORS.ruleSoft } },
    axisLabel: { color: SERIES_COLORS.ink2 },
    splitLine: { lineStyle: { color: SERIES_COLORS.ruleSoft, type: "dashed" } },
  },
};

let themeRegistered = false;

export function ensureQctTheme() {
  if (themeRegistered) return;
  echarts.registerTheme("qct-series", SERIES_ECHARTS_THEME);
  themeRegistered = true;
}

export { echarts };
export const QCT_SERIES_CHART_THEME = "qct-series";

/** Disable animation on large datasets for smoother filter updates. */
export function chartMotion(dataPointCount: number): { animation: boolean; animationDuration?: number } {
  if (dataPointCount > 24) return { animation: false };
  return { animation: true, animationDuration: 280 };
}
