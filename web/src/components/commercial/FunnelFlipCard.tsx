"use client";

import type { CommercialFunnelCard } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";

type Accent = "yellow" | "green" | "red";

type Props = {
  card: CommercialFunnelCard;
  flipped: boolean;
};

/** cards-ui: open funnel = yellow; Cerrado ganado = green; Cerrado perdido = red. */
function accentForStage(stage: string): Accent {
  const key = stage
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
  if (key.includes("ganado") || key.includes("closed won") || key === "won") return "green";
  if (key.includes("perdido") || key.includes("closed lost") || key === "lost") return "red";
  return "yellow";
}

const accentStyles: Record<
  Accent,
  { card: string; value: string; dot: string; pct: string }
> = {
  yellow: {
    card: "border-quick-yellow/35 bg-gradient-to-br from-quick-yellow/15 to-quick-black/60",
    value: "text-quick-yellow",
    dot: "bg-quick-yellow",
    pct: "text-quick-yellow",
  },
  green: {
    card: "border-emerald-400/35 bg-gradient-to-br from-emerald-400/10 to-quick-black/60",
    value: "text-emerald-400",
    dot: "bg-emerald-400",
    pct: "text-emerald-400",
  },
  red: {
    card: "border-red-400/35 bg-gradient-to-br from-red-400/10 to-quick-black/60",
    value: "text-red-400",
    dot: "bg-red-400",
    pct: "text-red-400",
  },
};

export default function FunnelFlipCard({ card, flipped }: Props) {
  const { t } = useTranslation();
  const accent = accentForStage(card.stage);
  const styles = accentStyles[accent];

  return (
    <div className="h-full min-h-[15rem] [perspective:1000px]">
      <div
        className={`relative h-full w-full transition-transform duration-500 [transform-style:preserve-3d] ${
          flipped ? "[transform:rotateY(180deg)]" : ""
        }`}
      >
        <CardFace
          stage={card.stage}
          styles={styles}
          value={card.count.toLocaleString("en-US")}
          meta={`${card.pctOfPool}% ${t("commercial.totalDeals")}`}
          syncDelta={card.syncDelta}
          owners={card.owners}
        />
        <CardFace
          stage={card.stage}
          styles={styles}
          value={`$${card.amountInStage.toLocaleString("en-US", { maximumFractionDigits: 0 })}`}
          meta={`${card.pctAmountOfPool}% ${t("commercial.totalAmount")}`}
          syncDelta={card.syncDelta}
          owners={card.ownersAmount}
          back
        />
      </div>
    </div>
  );
}

function CardFace({
  stage,
  styles,
  value,
  meta,
  owners,
  syncDelta,
  back = false,
}: {
  stage: string;
  styles: (typeof accentStyles)[Accent];
  value: string;
  meta: string;
  owners: { name: string; pct: number }[];
  syncDelta?: number;
  back?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div
      className={`absolute inset-0 flex flex-col overflow-hidden rounded-xl border p-4 sm:p-5 [backface-visibility:hidden] ${styles.card} ${
        back ? "[transform:rotateY(180deg)]" : ""
      }`}
    >
      <span className={`absolute right-3 top-3 h-2 w-2 rounded-full opacity-80 ${styles.dot}`} />
      <p className="pr-4 text-xs font-semibold uppercase leading-snug tracking-wide text-quick-gray-light sm:text-sm">
        {stage}
      </p>
      <p className={`mt-2 font-display text-3xl font-bold leading-none sm:text-4xl ${styles.value}`}>
        {value}
      </p>
      <p className="mt-1 text-xs text-quick-gray-light sm:text-sm">{meta}</p>
      {syncDelta != null && syncDelta > 0 && (
        <p className={`mt-0.5 text-[11px] font-semibold ${styles.pct}`}>
          +{syncDelta} {t("commercial.sinceLastSync")}
        </p>
      )}
      <OwnerList owners={owners} pctClass={styles.pct} />
    </div>
  );
}

function OwnerList({
  owners,
  pctClass,
}: {
  owners: { name: string; pct: number }[];
  pctClass: string;
}) {
  const { t } = useTranslation();

  if (!owners.length) {
    return (
      <div className="mt-3 border-t border-white/10 pt-2 text-xs text-quick-gray-light sm:text-sm">
        {t("commercial.withoutDistribution")}
      </div>
    );
  }
  return (
    <div className="mt-3 space-y-1 border-t border-white/10 pt-2">
      {owners.map((o) => (
        <p key={o.name} className="text-xs leading-snug text-quick-gray-light sm:text-[13px]">
          {o.name} · <span className={`font-semibold ${pctClass}`}>{o.pct}%</span>
        </p>
      ))}
    </div>
  );
}
