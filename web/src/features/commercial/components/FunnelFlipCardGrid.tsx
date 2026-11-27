"use client";

import { useState } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { CommercialFunnelCard } from "@/types/commercial";
import FunnelFlipCard from "@/features/commercial/components/FunnelFlipCard";

type Props = {
  cards: CommercialFunnelCard[];
  /** Business Prospecting: acentos 50 silver / 75 yellow / 90 green. */
  colorByProbability?: boolean;
  className?: string;
};

export default function FunnelFlipCardGrid({
  cards,
  colorByProbability,
  className,
}: Props) {
  const { t } = useTranslation();
  const [flipped, setFlipped] = useState(false);

  if (!cards.length) return null;

  return (
    <button
      type="button"
      onClick={() => setFlipped((v) => !v)}
      className={`w-full cursor-pointer text-left ${className ?? "mb-6"}`}
      aria-pressed={flipped}
      aria-label={t("commercial.flipHint")}
    >
      <div
        className={`grid items-stretch gap-3 ${
          cards.length <= 2
            ? "grid-cols-1 sm:grid-cols-2"
            : cards.length === 3
              ? "grid-cols-1 sm:grid-cols-3"
              : cards.length === 5
                ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
                : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4"
        }`}
      >
        {cards.map((card) => (
          <FunnelFlipCard
            key={card.stage}
            card={card}
            flipped={flipped}
            colorByProbability={colorByProbability}
          />
        ))}
      </div>
      <p className="mt-2 text-center text-[12px] text-cabina-t2">{t("commercial.flipHint")}</p>
    </button>
  );
}
