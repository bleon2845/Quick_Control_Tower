/** Quick Control Tower brand palette for ECharts. */
export const QCT_COLORS = {
  yellow: "#FDD402",
  yellowLight: "#FFE96A",
  green: "#A9FD02",
  brown: "#473B01",
  gray: "#B8B8B8",
  dark: "#1a1a1a",
  grid: "rgba(255,255,255,0.08)",
  text: "#B8B8B8",
  textLight: "#ffffff",
} as const;

export const ECHART_BASE = {
  backgroundColor: "transparent",
  textStyle: { color: QCT_COLORS.text, fontFamily: "inherit" },
  grid: { left: 48, right: 48, top: 40, bottom: 32, containLabel: true },
};

export function axisStyle() {
  return {
    axisLine: { lineStyle: { color: QCT_COLORS.grid } },
    axisLabel: { color: QCT_COLORS.text },
    splitLine: { lineStyle: { color: QCT_COLORS.grid, type: "dashed" as const } },
  };
}

export function legendStyle() {
  return {
    textStyle: { color: QCT_COLORS.text },
    top: 0,
  };
}

export function tooltipStyle() {
  return {
    backgroundColor: "rgba(26,26,26,0.95)",
    borderColor: "rgba(253,212,2,0.3)",
    textStyle: { color: QCT_COLORS.textLight },
  };
}
