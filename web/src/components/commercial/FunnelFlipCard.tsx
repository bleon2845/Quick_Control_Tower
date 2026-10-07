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
  "rounded-[6px] border border-ledger-rule border-l-[3px] bg-ledger-surface shadow-[0_1px_2px_rgba(28,27,25,0.05)]";
const VALUE = "font-sans text-[25px] font-semibold leading-none tracking-[-0.4px] text-ledger-ink tabular-nums";

const accentStyles: Record<
  Accent,
  { card: string; value: string; badge: string; pct: string }
> = {
  yellow: {
    card: `${CARD_SHELL} border-l-ledger-mid-bar`,
    value: VALUE,
    badge: "bg-ledger-mid-bg text-ledger-mid",
    pct: "text-ledger-mid",
  },
  green: {
    card: `${CARD_SHELL} border-l-ledger-pos`,
    value: VALUE,
    badge: "bg-ledger-pos-bg text-ledger-pos",
    pct: "text-ledger-pos",
  },
  lime: {
    card: `${CARD_SHELL} border-l-ledger-mid-bar`,
    value: VALUE,
    badge: "bg-ledger-mid-bg text-ledger-mid",
    pct: "text-ledger-mid",
  },
  red: {
    card: `${CARD_SHELL} border-l-ledger-neg`,
    value: VALUE,
    badge: "bg-ledger-neg-bg text-ledger-neg",
    pct: "text-ledger-neg",
  },
  silver: {
    card: `${CARD_SHELL} border-l-ledger-neutral`,
    value: VALUE,
    badge: "bg-ledger-neutral-bg text-ledger-ink-2",
    pct: "text-ledger-ink-2",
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
      <p className="pr-16 text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-2">
        {stage}
      </p>
      <p className={`mt-2 ${styles.value}`}>
        {value}
      </p>
      <p className="mt-1 text-xs text-ledger-ink-2 sm:text-sm">{meta}</p>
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
      <div className="mt-3 border-t border-ledger-rule pt-2 text-xs text-ledger-ink-2 sm:text-sm">
        {t("commercial.withoutDistribution")}
      </div>
    );
  }
  return (
    <div className="mt-3 space-y-1 border-t border-ledger-rule pt-2">
      {owners.map((o) => (
        <p key={o.name} className="text-xs leading-snug text-ledger-ink-2 sm:text-[13px]">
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
