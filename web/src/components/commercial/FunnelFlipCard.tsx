"use client";

import type { CommercialFunnelCard } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";

type Props = {
  card: CommercialFunnelCard;
  flipped: boolean;
};

export default function FunnelFlipCard({ card, flipped }: Props) {
  const { t } = useTranslation();

  return (
    <div className="h-[200px] [perspective:1000px]">
      <div
        className={`relative h-full w-full transition-transform duration-500 [transform-style:preserve-3d] ${
          flipped ? "[transform:rotateY(180deg)]" : ""
        }`}
      >
        <div className="absolute inset-0 flex flex-col rounded-xl border border-quick-yellow/25 bg-gradient-to-b from-quick-gray-dark to-quick-black p-4 [backface-visibility:hidden]">
          <p className="text-xs font-semibold uppercase tracking-wide text-quick-gray-light">{card.stage}</p>
          <p className="mt-2 font-display text-3xl font-bold text-white">{card.count}</p>
          <p className="text-xs text-quick-gray-light">
            {card.pctOfPool}% {t("commercial.totalDeals")}
          </p>
          <OwnerList owners={card.owners} />
        </div>
        <div className="absolute inset-0 flex flex-col rounded-xl border border-quick-yellow/25 bg-gradient-to-b from-quick-gray-dark to-quick-black p-4 [backface-visibility:hidden] [transform:rotateY(180deg)]">
          <p className="text-xs font-semibold uppercase tracking-wide text-quick-gray-light">{card.stage}</p>
          <p className="mt-2 font-display text-2xl font-bold text-quick-yellow">
            ${card.amountInStage.toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </p>
          <p className="text-xs text-quick-gray-light">
            {card.pctAmountOfPool}% {t("commercial.totalAmount")}
          </p>
          <OwnerList owners={card.ownersAmount} />
        </div>
      </div>
    </div>
  );
}

function OwnerList({ owners }: { owners: { name: string; pct: number }[] }) {
  const { t } = useTranslation();

  if (!owners.length) {
    return (
      <div className="mt-auto border-t border-white/10 pt-2 text-xs text-quick-gray-light">
        {t("commercial.withoutDistribution")}
      </div>
    );
  }
  return (
    <div className="mt-auto max-h-20 overflow-y-auto border-t border-white/10 pt-2">
      {owners.map((o) => (
        <p key={o.name} className="text-[11px] text-quick-gray-light">
          {o.name} · <span className="font-semibold text-quick-yellow">{o.pct}%</span>
        </p>
      ))}
    </div>
  );
}
