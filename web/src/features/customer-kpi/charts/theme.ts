/** Cabina chart colors. Names stay so options.ts can keep its series. */
export const LEDGER_COLORS = {
  paper: "#E9EBEE",
  surface: "#FFFFFF",
  rule: "#DDE0E5",
  ruleSoft: "#DDE0E5",
  ink: "#0E1013",
  ink2: "#4F5560",
  ink3: "#848A94",
  pos: "#13834A",
  posBg: "#E7F6EE",
  mid: "#B86200",
  midBar: "#FDD402",
  midBg: "#FFF8D6",
  neg: "#D23B3B",
  negBg: "#FDECEC",
  neutral: "#848A94",
  neutralBg: "#EEF0F2",
  series: ["#FDD402", "#3A3F47", "#3A3F47", "#3A3F47", "#5F6B85"] as const,
  compliance: "#E0B800",
  gold: "#E0B800",
  /** Label sitting on a yellow bar. */
  labelOnDark: "#0B0C0E",
  /** Label sitting outside a mark, on paper. */
  labelOutside: "#4F5560",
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
  color: ["#FDD402", "#3A3F47", "#5F6B85", "#13834A", "#B86200", "#45526B"],
  textStyle: { color: LEDGER_COLORS.ink2, fontFamily: "inherit" },
  grid: { left: 48, right: 48, top: 40, bottom: 32, containLabel: true },
};

export function axisStyle(axis: "x" | "y" = "x") {
  return {
    axisLine: { show: false },
    axisLabel: { color: LEDGER_COLORS.ink3, fontSize: 10.5 },
    splitLine:
      axis === "y"
        ? { show: true, lineStyle: { color: LEDGER_COLORS.rule } }
        : { show: false },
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
