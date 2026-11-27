/** Ledger palette — single source for platform charts. */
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
  series: ["#1C1B19", "#D9A800", "#8D887D", "#C9C3B5", "#5C5850"] as const,
  compliance: "#B8860B",
  gold: "#D9A800",
  /** Label sitting on a dark bar. */
  labelOnDark: "#FFFFFF",
  /** Label sitting outside a mark, on paper. */
  labelOutside: "#5C5850",
  /** US map ramp, light to ink. */
  map: ["#ECE8DF", "#DDD8CC", "#A9A498", "#5C5850", "#1C1B19"] as const,
  /** Funnel stages; the last step is the compliance gold. */
  funnel: ["#1C1B19", "#3D3A34", "#5C5850", "#8D887D", "#B8860B"] as const,
  /** Warehouse status distribution, low volume to high. */
  statusDistribution: [
    "#A8332B",
    "#C98A5A",
    "#D9A800",
    "#C9B458",
    "#A9A498",
    "#5C5850",
    "#8D887D",
    "#4F8F74",
    "#1F6F4A",
  ] as const,
} as const;

export const ECHART_BASE = {
  backgroundColor: "transparent",
  textStyle: { color: LEDGER_COLORS.ink2, fontFamily: "inherit" },
  grid: { left: 48, right: 48, top: 40, bottom: 32, containLabel: true },
};

export function axisStyle() {
  return {
    axisLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft } },
    axisLabel: { color: LEDGER_COLORS.ink2 },
    splitLine: { lineStyle: { color: LEDGER_COLORS.ruleSoft, type: "dashed" as const } },
  };
}

export function legendStyle() {
  return {
    textStyle: { color: LEDGER_COLORS.ink2 },
    top: 0,
  };
}

export function tooltipStyle() {
  return {
    backgroundColor: LEDGER_COLORS.surface,
    borderColor: LEDGER_COLORS.rule,
    textStyle: { color: LEDGER_COLORS.ink },
  };
}

export function seriesColor(index: number): string {
  const palette = LEDGER_COLORS.series;
  return palette[index % palette.length];
}
