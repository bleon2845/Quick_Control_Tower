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

export const STATUS_CLASSES: Record<
  FinanceStatus,
  { bar: string; value: string; chipBg: string; chipIcon: string }
> = {
  pos: {
    bar: "border-t-[3px] border-t-ledger-pos",
    value: "text-ledger-pos",
    chipBg: "bg-ledger-pos-bg",
    chipIcon: "text-ledger-pos",
  },
  mid: {
    bar: "border-t-[3px] border-t-ledger-mid-bar",
    value: "text-ledger-mid",
    chipBg: "bg-ledger-mid-bg",
    chipIcon: "text-ledger-mid",
  },
  neg: {
    bar: "border-t-[3px] border-t-ledger-neg",
    value: "text-ledger-neg",
    chipBg: "bg-ledger-neg-bg",
    chipIcon: "text-ledger-neg",
  },
  ink: {
    bar: "border-t-[3px] border-t-ledger-ink",
    value: "text-ledger-ink",
    chipBg: "bg-ledger-ink",
    chipIcon: "text-quick-yellow",
  },
  neutral: {
    bar: "border-t-[3px] border-t-ledger-neutral",
    value: "text-ledger-ink",
    chipBg: "bg-ledger-neutral-bg",
    chipIcon: "text-ledger-ink-2",
  },
};
