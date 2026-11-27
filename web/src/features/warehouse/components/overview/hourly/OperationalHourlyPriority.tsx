"use client";

import { useMemo, useState, type ReactNode } from "react";
import type {
  OperationalHourlyBoardClient,
  OperationalHourlyBoardStage,
  OperationalHourlyBoardStatus,
  OperationalHourlyPriorityBoard,
  OperationalHourlyView,
} from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";
import { fmt, formatMinutes, HOURLY_COLORS, panelClass } from "./hourlyFormat";
import { STATUS_MARK, StatusGlyph } from "./hourlyStatusMarks";

type Props = {
  priority: OperationalHourlyView["priority"];
  board: OperationalHourlyPriorityBoard;
};

const TIERS = ["Priority Urgent", "Priority 1", "Priority 2", "Priority 3"] as const;
const STAGES = ["unprocessed", "in_process", "ready_to_ship"] as const;
type StageKey = (typeof STAGES)[number];
const MUST_SHIP = new Set<string>(["Priority Urgent", "Priority 1"]);

const TIER_LABEL: Record<string, [string, string]> = {
  "Priority Urgent": ["urgent", "urgentHint"],
  "Priority 1": ["p1", "p1Hint"],
  "Priority 2": ["p2", "p2Hint"],
  "Priority 3": ["p3", "p3Hint"],
};

// Must-ship tiers get a deep ramp; Priority 2 and 3 stay light so they never
// compete with what has to leave today.
const TIER_RAMP: Record<string, { color: string; max: number }> = {
  "Priority Urgent": { color: "var(--neg)", max: 0.46 },
  "Priority 1": { color: "var(--warn)", max: 0.4 },
  "Priority 2": { color: "var(--y-ink)", max: 0.36 },
  "Priority 3": { color: "var(--pos)", max: 0.32 },
};

const TIER_HEADER: Record<string, string> = {
  "Priority Urgent": "color-mix(in srgb, var(--neg) 14%, white)",
  "Priority 1": "color-mix(in srgb, var(--warn) 14%, white)",
  "Priority 2": "color-mix(in srgb, var(--y) 24%, white)",
  "Priority 3": "color-mix(in srgb, var(--pos) 12%, white)",
};

/** Grid: client, must ship, Urgent + P1 (6), gap, P2 + P3 (6). */
const GRID_COLS =
  "grid-cols-[150px_116px_repeat(6,minmax(64px,1fr))_10px_repeat(6,minmax(64px,1fr))]";

const STAGE_LABEL: Record<StageKey, string> = {
  unprocessed: "groupUnprocessed",
  in_process: "groupInProcess",
  ready_to_ship: "groupReadyToShip",
};

const STAGE_SHORT: Record<StageKey, string> = {
  unprocessed: "groupUnprocessed",
  in_process: "groupInProcess",
  ready_to_ship: "readyShort",
};

function stageOf(
  client: OperationalHourlyBoardClient,
  tier: string,
  stage: StageKey,
): OperationalHourlyBoardStage | undefined {
  return client.tiers.find((item) => item.key === tier)?.stages.find((item) => item.stage === stage);
}

function combinedDelta(parts: Array<number | null | undefined>): number | null {
  if (parts.length === 0 || parts.some((item) => item == null)) return null;
  return parts.reduce<number>((sum, item) => sum + (item ?? 0), 0);
}

type CellTone = { background: string; dark: boolean };

/** Same scale for the whole matrix, so the biggest pile is the darkest box. */
function cellTone(tier: string, count: number, max: number): CellTone {
  const ramp = TIER_RAMP[tier] ?? { color: HOURLY_COLORS.ink, max: 0.6 };
  if (count <= 0 || max <= 0) return { background: "transparent", dark: false };
  const strength = 0.12 + (ramp.max - 0.12) * Math.sqrt(Math.min(count / max, 1));
  return {
    background: `color-mix(in srgb, ${ramp.color} ${Math.round(strength * 100)}%, white)`,
    dark: false,
  };
}

/** Puts a spacer between the must-ship tiers and Priority 2 / 3. */
function withTierGap(render: (tier: string) => ReactNode, gapKey: string): ReactNode[] {
  return TIERS.flatMap((tier) =>
    tier === "Priority 2" ? [<div key={`${gapKey}-gap`} aria-hidden />, render(tier)] : [render(tier)],
  );
}

const SUMMARY_SURFACE = "color-mix(in srgb, var(--warn) 16%, white)";
const SUMMARY_INK = "var(--neg)";

function SyncTrend({
  delta,
  previousCut,
  onDark = false,
  compact = false,
}: {
  delta: number | null;
  previousCut: string | null;
  onDark?: boolean;
  compact?: boolean;
}) {
  const { t } = useTranslation();
  if (previousCut == null || delta == null) return null;
  const versus = fmt(t("operationalOverview.hourly.vsPrev"), { time: previousCut });
  const quiet = onDark ? "text-white/70" : "text-cabina-t2";
  if (delta === 0) {
    return (
      <span className={quiet} title={versus}>
        =
      </span>
    );
  }
  const up = delta > 0;
  const tone = onDark ? (up ? "text-th-tx" : "text-th-tx") : up ? "text-cabina-neg" : "text-cabina-pos";
  const label = `${up ? "▲" : "▼"} ${Math.abs(delta)}`;
  return (
    <span className={tone} title={`${label} ${versus}`}>
      {compact ? label : `${label} ${versus}`}
    </span>
  );
}

/** Light to dark red. The card with the longest Packed wait is the darkest. */
function readyAgeTone(minutes: number, max: number): CellTone {
  const ratio = max > 0 ? Math.min(minutes / max, 1) : 1;
  const strength = 0.16 + 0.5 * Math.sqrt(ratio);
  return {
    background: `color-mix(in srgb, var(--neg) ${Math.round(strength * 100)}%, white)`,
    dark: false,
  };
}

function StatusLines({
  statuses,
  previousCut,
  colored = false,
}: {
  statuses: OperationalHourlyBoardStatus[];
  previousCut: string | null;
  /** Must Ship Today sits on white, so each status keeps its own color. */
  colored?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <ul className="space-y-1">
      {statuses.map((row) => {
        const mark = STATUS_MARK[row.status];
        const color = colored && mark ? mark.color : "var(--t1)";
        const full = t(`operationalOverview.statuses.${row.status}`);
        const short = t(`operationalOverview.hourly.statusShort.${row.status}`);
        return (
          <li key={row.status}>
            <div className="flex items-baseline justify-between gap-1 text-[10.5px] font-semibold" style={{ color }} title={full}>
              <span className="inline-flex min-w-0 items-center gap-1">
                <StatusGlyph status={row.status} className="h-3 w-3 shrink-0" color={color} />
                <span className="truncate">{short}</span>
              </span>
              <span className="tabular-nums">{row.count.toLocaleString()}</span>
            </div>
            <div className="text-[10px] font-semibold leading-tight">
              <SyncTrend delta={row.syncDelta} previousCut={previousCut} compact />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export default function OperationalHourlyPriority({ priority, board }: Props) {
  const { t } = useTranslation();
  const [allFlipped, setAllFlipped] = useState(false);
  const [overrides, setOverrides] = useState<Set<string>>(() => new Set());

  const cellMax = useMemo(() => {
    let max = 0;
    for (const client of board.clients) {
      for (const tier of TIERS) {
        for (const stage of STAGES) max = Math.max(max, stageOf(client, tier, stage)?.count ?? 0);
      }
    }
    return max;
  }, [board.clients]);

  const readyAgeMax = useMemo(() => {
    let max = 0;
    for (const client of board.clients) {
      for (const tier of TIERS) {
        if (!MUST_SHIP.has(tier)) continue;
        max = Math.max(max, stageOf(client, tier, "ready_to_ship")?.oldestPackedMinutes ?? 0);
      }
    }
    return max;
  }, [board.clients]);

  const isFlipped = (key: string) => (overrides.has(key) ? !allFlipped : allFlipped);

  const toggleCell = (key: string) => {
    setOverrides((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const totalStage = (tier: string, stage: StageKey) => {
    let count = 0;
    const deltas: Array<number | null> = [];
    const statuses = new Map<string, { count: number; deltas: Array<number | null> }>();
    for (const client of board.clients) {
      const cell = stageOf(client, tier, stage);
      const cellCount = cell?.count ?? 0;
      count += cellCount;
      if (cellCount > 0) deltas.push(cell?.syncDelta ?? null);
      for (const row of cell?.statuses ?? []) {
        const current = statuses.get(row.status) ?? { count: 0, deltas: [] };
        current.count += row.count;
        current.deltas.push(row.syncDelta);
        statuses.set(row.status, current);
      }
    }
    return {
      count,
      syncDelta: combinedDelta(deltas),
      statuses: [...statuses.entries()].map(([status, value]) => ({
        status,
        count: value.count,
        syncDelta: combinedDelta(value.deltas),
      })),
    };
  };

  const tierCount = (tier: string) =>
    board.clients.reduce((sum, client) => sum + (client.tiers.find((item) => item.key === tier)?.count ?? 0), 0);

  return (
    <div className={`${panelClass} px-4 pb-4 pt-3.5`}>
      <div className="mb-3 flex justify-end">
        <button
          type="button"
          aria-pressed={allFlipped}
          onClick={() => {
            setAllFlipped((current) => !current);
            setOverrides(new Set());
          }}
          className={`inline-flex items-center rounded-[6px] border border-cabina-b1 px-2.5 py-1 text-[12px] font-medium hover:border-cabina-t1 focus:outline-none focus-visible:ring-2 focus-visible:ring-cabina-y focus-visible:ring-offset-2 ${
            allFlipped ? "bg-cabina-t1 text-th-tx" : "bg-cabina-s1 text-cabina-t1"
          }`}
        >
          {allFlipped
            ? t("operationalOverview.hourly.boardStages")
            : t("operationalOverview.hourly.boardStatuses")}
        </button>
      </div>

      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
        <article
          className="rounded-[8px] border border-cabina-b1 px-3 py-2.5"
          style={{ background: SUMMARY_SURFACE, boxShadow: `inset 0 4px 0 ${SUMMARY_INK}` }}
        >
          <div className="text-[12px] font-semibold text-cabina-t1">{t("operationalOverview.hourly.mustShipToday")}</div>
          <div className="text-[11px] text-cabina-t2">{t("operationalOverview.hourly.stillOpen")}</div>
          <div className="mt-1 text-[32px] font-semibold leading-none tabular-nums" style={{ color: SUMMARY_INK }}>
            {priority.mustShipToday.toLocaleString()}
          </div>
          <p className="mt-2 text-[11px] leading-snug text-cabina-t2">
            {fmt(t("operationalOverview.hourly.alreadyShipped"), { n: board.mustShipShippedToday })}
          </p>
        </article>
        {TIERS.map((tier) => {
          const [label, hint] = TIER_LABEL[tier];
          const edge = HOURLY_COLORS.priority[tier] ?? HOURLY_COLORS.ink;
          const must = MUST_SHIP.has(tier);
          return (
            <article
              key={tier}
              className="rounded-[8px] border border-cabina-b1 px-3 py-2.5"
              style={{ boxShadow: `inset 0 4px 0 ${edge}`, background: must ? TIER_HEADER[tier] : "var(--ledger-surface)" }}
            >
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[12px] font-semibold text-cabina-t1">{t(`operationalOverview.hourly.${label}`)}</span>
                <span className="text-[11px] text-cabina-t2">{t(`operationalOverview.hourly.${hint}`)}</span>
              </div>
              <div
                className="mt-1 text-[32px] font-semibold leading-none tabular-nums"
                style={{ color: must ? edge : HOURLY_COLORS.ink }}
              >
                {tierCount(tier).toLocaleString()}
              </div>
              <ul className="mt-2 space-y-0.5">
                {STAGES.map((stage) => {
                  const row = totalStage(tier, stage);
                  return (
                    <li key={stage} className="flex items-baseline justify-between gap-2 text-[11.5px]">
                      <span className="text-cabina-t2">{t(`operationalOverview.hourly.${STAGE_SHORT[stage]}`)}</span>
                      <span className="text-right">
                        <span className="font-semibold tabular-nums text-cabina-t1">{row.count.toLocaleString()}</span>
                        <span className="ml-1.5 text-[10px] font-semibold">
                          <SyncTrend delta={row.syncDelta} previousCut={board.previousCut} />
                        </span>
                      </span>
                    </li>
                  );
                })}
              </ul>
            </article>
          );
        })}
      </div>

      <div className="mt-4 overflow-x-auto">
        <div className={`grid min-w-[1220px] ${GRID_COLS} gap-x-[3px] gap-y-[3px]`}>
          {/* Row 1: the must-ship bracket over Urgent + Priority 1. */}
          <div className="col-span-2" />
          <div className="col-span-6 flex items-center gap-2 border-b-2 border-cabina-t1 pb-1">
            <span className="text-[12px] font-semibold text-cabina-t1">{t("operationalOverview.hourly.mustShipToday")}</span>
          </div>
          <div />
          <div className="col-span-6" />

          {/* Row 2: tier headers. */}
          <div className="col-span-2" />
          {withTierGap((tier) => {
            const [label, hint] = TIER_LABEL[tier];
            const edge = HOURLY_COLORS.priority[tier] ?? HOURLY_COLORS.ink;
            return (
              <div
                key={tier}
                className="col-span-3 flex items-baseline justify-between gap-2 rounded-t-[4px] px-2.5 py-1.5"
                style={{ background: TIER_HEADER[tier], boxShadow: `inset 0 3px 0 ${edge}` }}
              >
                <span className="text-[12.5px] font-semibold text-cabina-t1">{t(`operationalOverview.hourly.${label}`)}</span>
                <span className="text-[11px] text-cabina-t2">{t(`operationalOverview.hourly.${hint}`)}</span>
              </div>
            );
          }, "tier-head")}

          {/* Row 3: column labels. */}
          <div className="self-end px-1 pb-1 text-[11px] font-semibold text-cabina-t2">
            {t("operationalOverview.hourly.client")}
          </div>
          <div className="self-end px-1 pb-1 text-[11px] font-semibold text-cabina-t1">
            {t("operationalOverview.hourly.mustShipToday")}
          </div>
          {withTierGap(
            (tier) =>
              STAGES.map((stage) => (
                <div
                  key={`${tier}-${stage}`}
                  className="self-end border-b border-cabina-b1 px-1.5 pb-1 text-[11px] font-medium leading-tight text-cabina-t2"
                >
                  {t(`operationalOverview.hourly.${STAGE_SHORT[stage]}`)}
                </div>
              )),
            "stage-head",
          )}

          {board.clients.map((client) => (
            <ClientRow
              key={client.client}
              client={client}
              cellMax={cellMax}
              readyAgeMax={readyAgeMax}
              previousCut={board.previousCut}
              isFlipped={isFlipped}
              onToggle={toggleCell}
            />
          ))}

          {/* Totals. */}
          <div
            className="mt-1 flex items-center rounded-[4px] px-2.5 text-[12.5px] font-semibold text-cabina-t1"
            style={{ background: SUMMARY_SURFACE }}
          >
            {t("operationalOverview.hourly.allClients")}
          </div>
          <div
            className="mt-1 flex flex-col justify-center rounded-[4px] px-2.5 py-2"
            style={{ background: SUMMARY_SURFACE, color: SUMMARY_INK }}
          >
            <span className="text-[22px] font-semibold leading-none tabular-nums">{priority.mustShipToday.toLocaleString()}</span>
          </div>
          {withTierGap(
            (tier) =>
              STAGES.map((stage) => {
                const row = totalStage(tier, stage);
                const key = `all:${tier}:${stage}`;
                const packedMinutes =
                  stage === "ready_to_ship" && MUST_SHIP.has(tier)
                    ? Math.max(
                        0,
                        ...board.clients.map((client) => stageOf(client, tier, stage)?.oldestPackedMinutes ?? 0),
                      )
                    : 0;
                const wait = packedMinutes > 0 ? formatMinutes(packedMinutes) : null;
                return (
                  <div key={key} className="mt-1">
                    <FlipCell
                      cellKey={key}
                      count={row.count}
                      syncDelta={row.syncDelta}
                      statuses={row.statuses}
                      tone={
                        wait
                          ? readyAgeTone(packedMinutes, readyAgeMax)
                          : { background: TIER_HEADER[tier] ?? SUMMARY_SURFACE, dark: false }
                      }
                      packedWait={wait}
                      previousCut={board.previousCut}
                      flipped={isFlipped(key)}
                      onToggle={toggleCell}
                      label={`${t("operationalOverview.hourly.allClients")} ${t(`operationalOverview.hourly.${TIER_LABEL[tier][0]}`)} ${t(`operationalOverview.hourly.${STAGE_LABEL[stage]}`)}`}
                    />
                  </div>
                );
              }),
            "totals",
          )}
        </div>
      </div>

      <p className="mt-3 border-t border-cabina-b1 pt-2.5 text-[11.5px] text-cabina-t2">
        {t("operationalOverview.hourly.priorityRule")}
      </p>
    </div>
  );
}

function ClientRow({
  client,
  cellMax,
  readyAgeMax,
  previousCut,
  isFlipped,
  onToggle,
}: {
  client: OperationalHourlyBoardClient;
  cellMax: number;
  readyAgeMax: number;
  previousCut: string | null;
  isFlipped: (key: string) => boolean;
  onToggle: (key: string) => void;
}) {
  const { t } = useTranslation();
  const mustKey = `${client.client}:must`;
  const late = client.mustShipNotStarted > 0;
  return (
    <>
      <div
        className="flex flex-col justify-center border-l-[3px] py-1.5 pl-2 pr-1"
        style={{ borderColor: late ? HOURLY_COLORS.neg : "transparent" }}
      >
        <div className="truncate text-[13px] font-semibold text-cabina-t1">{client.client}</div>
        <div className="text-[11px] text-cabina-t2">
          {fmt(t("operationalOverview.hourly.openCount"), { n: client.openOrders })}
        </div>
      </div>
      <MustShipCell
        client={client}
        cellKey={mustKey}
        previousCut={previousCut}
        flipped={isFlipped(mustKey)}
        onToggle={onToggle}
      />
      {withTierGap(
        (tier) =>
          STAGES.map((stage) => {
            const cell = stageOf(client, tier, stage);
            const key = `${client.client}:${tier}:${stage}`;
            const packedMinutes =
              stage === "ready_to_ship" && MUST_SHIP.has(tier) ? cell?.oldestPackedMinutes ?? null : null;
            const wait = packedMinutes != null && packedMinutes > 0 ? formatMinutes(packedMinutes) : null;
            return (
              <FlipCell
                key={key}
                cellKey={key}
                count={cell?.count ?? 0}
                syncDelta={cell?.syncDelta ?? null}
                statuses={cell?.statuses ?? []}
                tone={
                  wait != null
                    ? readyAgeTone(packedMinutes ?? 0, readyAgeMax)
                    : cellTone(tier, cell?.count ?? 0, cellMax)
                }
                packedWait={wait}
                previousCut={previousCut}
                flipped={isFlipped(key)}
                onToggle={onToggle}
                label={`${client.client} ${t(`operationalOverview.hourly.${TIER_LABEL[tier][0]}`)} ${t(`operationalOverview.hourly.${STAGE_LABEL[stage]}`)}`}
              />
            );
          }),
        `${client.client}-cells`,
      )}
    </>
  );
}

function MustShipCell({
  client,
  cellKey,
  previousCut,
  flipped,
  onToggle,
}: {
  client: OperationalHourlyBoardClient;
  cellKey: string;
  previousCut: string | null;
  flipped: boolean;
  onToggle: (key: string) => void;
}) {
  const { t } = useTranslation();
  if (client.mustShipToday <= 0) {
    return (
      <div className="flex min-h-[58px] items-center rounded-[4px] border border-dashed border-cabina-b1 px-2.5 text-[11px] text-cabina-t2">
        —
      </div>
    );
  }
  const statuses = MUST_SHIP_STATUSES(client);
  const delta = combinedDelta(statuses.map((row) => row.syncDelta));
  const late = client.mustShipNotStarted > 0;
  return (
    <FlipCell
      cellKey={cellKey}
      count={client.mustShipToday}
      syncDelta={delta}
      statuses={statuses}
      tone={{ background: "var(--ledger-surface)", dark: false }}
      numberColor={late ? HOURLY_COLORS.neg : HOURLY_COLORS.ink}
      frame
      center
      coloredStatuses
      previousCut={previousCut}
      flipped={flipped}
      onToggle={onToggle}
      label={`${client.client} ${t("operationalOverview.hourly.mustShipToday")}`}
    />
  );
}

function MUST_SHIP_STATUSES(client: OperationalHourlyBoardClient): OperationalHourlyBoardStatus[] {
  const merged = new Map<string, { count: number; deltas: Array<number | null> }>();
  for (const tier of client.tiers) {
    if (!MUST_SHIP.has(tier.key)) continue;
    for (const stage of tier.stages) {
      for (const row of stage.statuses) {
        const current = merged.get(row.status) ?? { count: 0, deltas: [] };
        current.count += row.count;
        current.deltas.push(row.syncDelta);
        merged.set(row.status, current);
      }
    }
  }
  return [...merged.entries()].map(([status, value]) => ({
    status,
    count: value.count,
    syncDelta: combinedDelta(value.deltas),
  }));
}

function FlipCell({
  cellKey,
  count,
  syncDelta,
  statuses,
  tone,
  numberColor,
  frame = false,
  center = false,
  coloredStatuses = false,
  packedWait = null,
  previousCut,
  flipped,
  onToggle,
  onDark = false,
  label,
}: {
  cellKey: string;
  count: number;
  syncDelta: number | null;
  statuses: OperationalHourlyBoardStatus[];
  tone: CellTone;
  /** Overrides the automatic black / white number. */
  numberColor?: string;
  /** Heavy outline used by the Must ship today column. */
  frame?: boolean;
  /** Centers the count on the white Must Ship Today cards. */
  center?: boolean;
  /** Keeps each Mintsoft status in its own color. */
  coloredStatuses?: boolean;
  /** Longest Packed wait, shown on the back at the same size as the statuses. */
  packedWait?: string | null;
  previousCut: string | null;
  flipped: boolean;
  onToggle: (key: string) => void;
  onDark?: boolean;
  label: string;
}) {
  if (count <= 0) {
    return (
      <div
        className={`flex h-full min-h-[58px] items-center justify-center rounded-[4px] text-[12px] ${
          onDark ? "qct-dark bg-cabina-t1 text-white/35" : "bg-cabina-bg text-ledger-rule"
        }`}
        aria-hidden
      >
        —
      </div>
    );
  }
  const darkText = onDark || tone.dark;
  const ink = numberColor ?? (darkText ? "var(--th-tx)" : HOURLY_COLORS.ink);
  return (
    <button
      type="button"
      aria-pressed={flipped}
      aria-label={label}
      onClick={() => onToggle(cellKey)}
      className={`h-full min-h-[58px] w-full rounded-[4px] text-left outline-offset-2 transition-shadow [perspective:800px] hover:shadow-[inset_0_0_0_2px_rgba(28,27,25,0.55)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-ledger-ink ${
        darkText ? "qct-dark" : ""
      } ${frame ? "border-2 border-cabina-t1" : ""}`}
      style={{ background: tone.background }}
    >
      <span
        className={`relative grid h-full transition-transform duration-500 [transform-style:preserve-3d] ${
          flipped ? "[transform:rotateY(180deg)]" : ""
        }`}
      >
        <span
          className={`col-start-1 row-start-1 flex h-full flex-col px-2 py-1.5 [backface-visibility:hidden] ${
            center ? "items-center justify-center text-center" : ""
          } ${flipped ? "invisible" : ""}`}
        >
          <span className="text-[19px] font-semibold leading-none tabular-nums" style={{ color: ink }}>
            {count.toLocaleString()}
          </span>
          <span className={`${center ? "mt-1" : "mt-auto pt-0.5"} text-[10px] font-semibold leading-tight`}>
            <SyncTrend delta={syncDelta} previousCut={previousCut} onDark={darkText} compact />
          </span>
        </span>
        {/* The back only takes room while it is showing, so rows keep one height. */}
        <span
          className={`px-2 py-1.5 [transform:rotateY(180deg)] [backface-visibility:hidden] ${
            flipped
              ? `col-start-1 row-start-1${packedWait ? " flex h-full items-center justify-center" : ""}`
              : "invisible absolute inset-0 overflow-hidden"
          }`}
        >
          {packedWait ? (
            <span className="text-[10.5px] font-semibold tabular-nums leading-tight text-cabina-t1">{packedWait}</span>
          ) : (
            <StatusLines statuses={statuses} previousCut={previousCut} colored={coloredStatuses} />
          )}
        </span>
      </span>
    </button>
  );
}
