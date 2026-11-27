"use client";

import type { CommercialFunnelCard, CommercialOwnerShare } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";

type Accent = "yellow" | "green" | "red" | "silver" | "lime";

type Props = {
  card: CommercialFunnelCard;
  flipped: boolean;
  /** Colores por 50/75/90 (Business Prospecting). */
  colorByProbability?: boolean;
};

/** cards-ui: open funnel = yellow; Cerrado ganado = green; Cerrado perdido = red. */
function accentForStage(stage: string, colorByProbability?: boolean): Accent {
  const key = stage
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");

  if (colorByProbability || /^(50|75|90)\s*%$/.test(key)) {
    if (key.startsWith("50") || key.startsWith("75")) return "silver";
    if (key.startsWith("90")) return "yellow";
  }

  if (key.includes("ganado") || key.includes("won")) return "green";
  if (key.includes("perdido") || key.includes("lost")) return "red";
  return "yellow";
}

const CARD_SHELL =
  "rounded-xl border border-cabina-b1 border-l-4 bg-cabina-s1 shadow-card";
const VALUE = "font-sans text-[25px] font-semibold leading-none tracking-[-0.4px] text-cabina-t1 tabular-nums";

const accentStyles: Record<
  Accent,
  { card: string; value: string; badge: string; pct: string }
> = {
  yellow: {
    card: `${CARD_SHELL} border-l-cabina-y`,
    value: VALUE,
    badge: "bg-cabina-y-soft text-cabina-y-ink",
    pct: "text-cabina-y-ink",
  },
  green: {
    card: `${CARD_SHELL} border-l-cabina-pos`,
    value: VALUE,
    badge: "bg-series-pos-bg text-series-pos",
    pct: "text-series-pos",
  },
  lime: {
    card: `${CARD_SHELL} border-l-cabina-y`,
    value: VALUE,
    badge: "bg-cabina-y-soft text-cabina-y-ink",
    pct: "text-cabina-y-ink",
  },
  red: {
    card: `${CARD_SHELL} border-l-cabina-neg`,
    value: VALUE,
    badge: "bg-error-wash text-error-ink",
    pct: "text-error-ink",
  },
  silver: {
    card: `${CARD_SHELL} border-l-cabina-t3`,
    value: VALUE,
    badge: "bg-cabina-s3 text-cabina-t2",
    pct: "text-cabina-t2",
  },
};

export default function FunnelFlipCard({ card, flipped, colorByProbability }: Props) {
  const { t } = useTranslation();
  const accent = accentForStage(card.stage, colorByProbability);
  const styles = accentStyles[accent];
  const showOwnerMetrics =
    Boolean(colorByProbability) ||
    Boolean(card.owners.some((o) => o.count != null) || card.ownersAmount.some((o) => o.amount != null));

  return (
    <div className="h-full min-h-[15rem] [perspective:1000px]">
      <div
        className={`relative h-full w-full transition-transform duration-500 motion-reduce:transition-none [transform-style:preserve-3d] ${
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
          ownerFace="count"
          showOwnerMetrics={showOwnerMetrics}
        />
        <CardFace
          stage={card.stage}
          styles={styles}
          value={`$${card.amountInStage.toLocaleString("en-US", { maximumFractionDigits: 0 })}`}
          meta={`${card.pctAmountOfPool}% ${t("commercial.totalAmount")}`}
          syncDelta={card.syncDelta}
          owners={card.ownersAmount}
          ownerFace="amount"
          showOwnerMetrics={showOwnerMetrics}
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
  ownerFace,
  showOwnerMetrics,
  back = false,
}: {
  stage: string;
  styles: (typeof accentStyles)[Accent];
  value: string;
  meta: string;
  owners: CommercialOwnerShare[];
  syncDelta?: number;
  ownerFace: "count" | "amount";
  showOwnerMetrics: boolean;
  back?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div
      className={`absolute inset-0 flex flex-col overflow-hidden p-4 [backface-visibility:hidden] sm:p-5 ${styles.card} ${
        back ? "[transform:rotateY(180deg)]" : ""
      }`}
    >
      <p className="pr-16 text-[11px] font-semibold uppercase tracking-wide text-cabina-t2">
        {stage}
      </p>
      <p className={`mt-2 ${styles.value}`}>
        {value}
      </p>
      <p className="mt-1 text-xs text-cabina-t2 sm:text-sm">{meta}</p>
      {syncDelta != null && syncDelta > 0 && (
        <p className={`mt-2 inline-flex w-fit items-center rounded-[4px] px-1.5 py-0.5 text-[11px] font-semibold ${styles.badge}`}>
          +{syncDelta} {t("commercial.sinceLastSync")}
        </p>
      )}
      <OwnerList
        owners={owners}
        pctClass={styles.pct}
        ownerFace={ownerFace}
        showOwnerMetrics={showOwnerMetrics}
      />
    </div>
  );
}

function OwnerList({
  owners,
  pctClass,
  ownerFace,
  showOwnerMetrics,
}: {
  owners: CommercialOwnerShare[];
  pctClass: string;
  ownerFace: "count" | "amount";
  showOwnerMetrics: boolean;
}) {
  const { t } = useTranslation();

  if (!owners.length) {
    return (
      <div className="mt-3 border-t border-cabina-b1 pt-2 text-xs text-cabina-t2 sm:text-sm">
        {t("commercial.withoutDistribution")}
      </div>
    );
  }
  return (
    <div className="mt-3 space-y-1 border-t border-cabina-b1 pt-2">
      {owners.map((o) => (
        <p key={o.name} className="text-xs leading-snug text-cabina-t2 sm:text-[13px]">
          {o.name} ·{" "}
          <span className={`font-semibold ${pctClass}`}>
            {formatOwnerMetric(o, ownerFace, showOwnerMetrics)}
          </span>
        </p>
      ))}
    </div>
  );
}

function formatOwnerMetric(
  owner: CommercialOwnerShare,
  face: "count" | "amount",
  showOwnerMetrics: boolean,
): string {
  if (!showOwnerMetrics) {
    return `${owner.pct}%`;
  }
  if (face === "count") {
    const n = owner.count ?? 0;
    return `${n.toLocaleString("en-US")} - ${owner.pct}%`;
  }
  const amt = owner.amount ?? 0;
  return `$${amt.toLocaleString("en-US", { maximumFractionDigits: 0 })} - ${owner.pct}%`;
}
