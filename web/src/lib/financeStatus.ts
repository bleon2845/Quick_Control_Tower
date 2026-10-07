export type FinanceStatus = "pos" | "mid" | "neg" | "ink" | "neutral";

export function accentToStatus(accentColor?: string): FinanceStatus {
  const color = (accentColor ?? "#FDD402").toUpperCase();
  if (color === "#4ADE80") return "pos";
  if (color === "#FF5C5C") return "neg";
  if (color === "#FFFFFF") return "ink";
  if (color === "#A5A5A5") return "neutral";
  if (color === "#FDD402") return "mid";
  return "mid";
}

/** Left-edge color. Kept as a literal so the 3px rule is not lost to Tailwind border shorthand order. */
export const STATUS_EDGE_COLOR: Record<FinanceStatus, string> = {
  pos: "#1F6F4A",
  mid: "#FDD402",
  neg: "#A8332B",
  ink: "#1C1B19",
  neutral: "#A9A498",
};

export const STATUS_BAR_COLOR: Record<FinanceStatus, string> = {
  pos: "#1F6F4A",
  mid: "#FDD402",
  neg: "#A8332B",
  ink: "#1C1B19",
  neutral: "#A9A498",
};

export const STATUS_CLASSES: Record<
  FinanceStatus,
  { chip: string; badge: string }
> = {
  pos: {
    chip: "bg-ledger-pos-bg text-ledger-pos",
    badge: "bg-ledger-pos-bg text-ledger-pos",
  },
  mid: {
    chip: "bg-ledger-mid-bg text-ledger-mid",
    badge: "bg-ledger-mid-bg text-ledger-mid",
  },
  neg: {
    chip: "bg-ledger-neg-bg text-ledger-neg",
    badge: "bg-ledger-neg-bg text-ledger-neg",
  },
  ink: {
    chip: "bg-ledger-ink text-[#FDD402]",
    badge: "bg-ledger-neutral-bg text-ledger-ink-2",
  },
  neutral: {
    chip: "bg-ledger-neutral-bg text-ledger-neutral",
    badge: "bg-ledger-neutral-bg text-ledger-ink-2",
  },
};
