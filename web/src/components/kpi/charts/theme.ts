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

export const LEDGER_COLORS = {
  paper: "#FAF8F4",
  surface: "#FFFFFF",
  rule: "#D9D4C8",
  ruleSoft: "#E8E4DA",
  ink: "#1C1B19",
  ink2: "#5C5850",
  ink3: "#8D887D",
  pos: "#1F6F4A",
  posBg: "#E6F0E8",
  mid: "#8A6400",
  midBar: "#FDD402",
  midBg: "#FBF3D0",
  neg: "#A8332B",
  negBg: "#F6E3DF",
  neutral: "#A9A498",
  neutralBg: "#F0EDE6",
  series: ["#1C1B19", "#D9A800", "#8D887D", "#C9C3B5", "#1F6F4A"] as const,
  compliance: "#B8860B",
  gold: "#D9A800",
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
