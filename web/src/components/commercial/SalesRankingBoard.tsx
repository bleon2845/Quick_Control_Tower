"use client";

import { LEDGER_COLORS } from "@/components/kpi/charts/theme";
import type { CommercialRankingRow } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  rows: CommercialRankingRow[];
  dealsLabel: string;
  emptyMessage: string;
};

function medalStyle(rank: number): { bg: string; border: string; text: string } {
  if (rank === 1) return { bg: LEDGER_COLORS.midBg, border: LEDGER_COLORS.mid, text: LEDGER_COLORS.ink };
  if (rank === 2) return { bg: LEDGER_COLORS.neutralBg, border: LEDGER_COLORS.neutral, text: LEDGER_COLORS.ink };
  if (rank === 3) return { bg: LEDGER_COLORS.paper, border: LEDGER_COLORS.rule, text: LEDGER_COLORS.ink };
  return { bg: LEDGER_COLORS.surface, border: LEDGER_COLORS.rule, text: LEDGER_COLORS.ink2 };
}

export default function SalesRankingBoard({ rows, dealsLabel, emptyMessage }: Props) {
  const { t } = useTranslation();

  if (!rows.length) {
    return <p className="mb-6 text-sm text-ledger-ink-2">{emptyMessage}</p>;
  }

  return (
    <div className="mb-6 grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {rows.map((row) => {
        const style = medalStyle(row.rank);
        return (
          <div
            key={`${row.rank}-${row.ownerName}`}
            className="flex min-w-0 w-full flex-col gap-3 rounded-[6px] border border-ledger-rule bg-ledger-surface px-4 py-3 shadow-[0_1px_2px_rgba(28,27,25,0.05)]"
          >
            <div className="flex items-center gap-3">
              <div
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border-2 text-sm font-black shadow-lg"
                style={{
                  background: style.bg,
                  borderColor: style.border,
                  color: style.text,
                }}
              >
                {row.rank}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-ledger-ink">{row.ownerName}</p>
                <p className="text-xs text-ledger-ink-3">
                  {row.dealCount} {dealsLabel}
                </p>
              </div>
            </div>
            <div>
              <p className="font-sans text-[22px] font-semibold tracking-[-0.4px] text-ledger-ink tabular-nums">
                ${row.totalAmount.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </p>
              <p className="text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
                {t("commercial.totalAmount")}
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
