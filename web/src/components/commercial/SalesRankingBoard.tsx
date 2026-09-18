"use client";

import type { CommercialRankingRow } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  rows: CommercialRankingRow[];
  dealsLabel: string;
  emptyMessage: string;
};

function medalStyle(rank: number): { bg: string; border: string; text: string } {
  if (rank === 1) return { bg: "linear-gradient(155deg,#f5e6a8,#c9a227)", border: "#7a6218", text: "#111" };
  if (rank === 2) return { bg: "linear-gradient(155deg,#f2f2f2,#a8a8a8)", border: "#5a5a5a", text: "#111" };
  if (rank === 3) return { bg: "linear-gradient(155deg,#e8b090,#a86a3a)", border: "#5c3d22", text: "#111" };
  return { bg: "linear-gradient(155deg,#3a3a3a,#222)", border: "#444", text: "#F0F0F0" };
}

export default function SalesRankingBoard({ rows, dealsLabel, emptyMessage }: Props) {
  const { t } = useTranslation();

  if (!rows.length) {
    return <p className="mb-6 text-sm text-quick-gray-light">{emptyMessage}</p>;
  }

  return (
    <div className="mb-6 grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {rows.map((row) => {
        const style = medalStyle(row.rank);
        return (
          <div
            key={`${row.rank}-${row.ownerName}`}
            className="flex min-w-0 w-full flex-col gap-3 rounded-xl border border-quick-yellow/20 bg-gradient-to-b from-quick-gray-dark/80 to-quick-black/90 px-4 py-3"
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
                <p className="truncate font-bold text-white">{row.ownerName}</p>
                <p className="text-xs text-quick-gray-light">
                  {row.dealCount} {dealsLabel}
                </p>
              </div>
            </div>
            <div>
              <p className="font-display text-xl font-bold text-quick-yellow">
                ${row.totalAmount.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </p>
              <p className="text-[10px] font-semibold uppercase tracking-widest text-quick-gray-light">
                {t("commercial.totalAmount")}
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
