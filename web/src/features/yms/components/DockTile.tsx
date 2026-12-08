"use client";

import { ArrowUpFromLine } from "lucide-react";
import { siteClockTime } from "@/features/yms/model/format";
import { shortApptNumber, type DockTileView } from "@/features/yms/model/dock-tile";
import { dockTileClass } from "@/features/yms/model/status";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type DockTileProps = {
  code: string;
  isRamp: boolean;
  directionLabel: string;
  outOfServiceNote: string | null;
  tile: DockTileView;
  timeZone: string;
  labels: {
    dockWord: string;
    ramp: string;
    live: Record<string, string>;
    next: string;
    minutes: string;
    overMinutes: string;
    plateLabel: string;
  };
  onOpen?: (number: string) => void;
};

export function DockTile({
  code,
  isRamp,
  directionLabel,
  outOfServiceNote,
  tile,
  timeZone,
  labels,
  onOpen,
}: DockTileProps) {
  const openNumber = tile.current?.number ?? tile.next?.number ?? null;
  const clickable = Boolean(openNumber && onOpen);

  let linePrimary: string | null = null;
  let linePrimaryTitle: string | null = null;
  if (tile.state === "in_operation" || tile.state === "over_time") {
    if (tile.current) {
      const short = shortApptNumber(tile.current.number);
      linePrimary = `#${short} · ${tile.current.clientShort}`;
      linePrimaryTitle = `#${tile.current.number} · ${tile.current.clientShort}`;
    }
  } else if (tile.state === "reserved" && tile.next) {
    const short = shortApptNumber(tile.next.number);
    const clock = siteClockTime(tile.next.startAt, timeZone);
    linePrimary = `${labels.next} #${short} · ${clock}`;
    linePrimaryTitle = `${labels.next} #${tile.next.number} · ${clock}`;
  } else if (tile.state === "free") {
    linePrimary = labels.live.free;
    linePrimaryTitle = linePrimary;
  } else if (tile.state === "out_of_service") {
    linePrimary = outOfServiceNote || labels.live.out_of_service;
    linePrimaryTitle = linePrimary;
  } else {
    linePrimary = directionLabel;
    linePrimaryTitle = directionLabel;
  }

  const overLabel =
    tile.state === "over_time" && tile.current?.minutesOver != null
      ? labels.overMinutes.replace("{n}", String(tile.current.minutesOver))
      : null;
  const lineSecondary =
    (tile.state === "in_operation" || tile.state === "over_time") && tile.current
      ? [
          tile.current.plate,
          overLabel ??
            (tile.current.minutes != null
              ? labels.minutes.replace("{n}", String(tile.current.minutes))
              : null),
        ]
          .filter(Boolean)
          .join(" · ")
      : null;

  const kindWord = isRamp ? labels.ramp : labels.dockWord;
  // "neutral" (días que no son hoy) no se traduce ni se anuncia en aria.
  const stateLabel =
    tile.state === "neutral" ? null : (labels.live[tile.state] ?? tile.state);
  const aria = [
    `${kindWord} ${code}`,
    stateLabel,
    tile.current?.number ?? null,
    tile.current?.clientShort ?? null,
    tile.current?.plate
      ? labels.plateLabel.replace("{plate}", tile.current.plate)
      : null,
    overLabel ??
      (tile.current?.minutes != null
        ? labels.minutes.replace("{n}", String(tile.current.minutes))
        : null),
    tile.next && !tile.current ? tile.next.number : null,
  ]
    .filter(Boolean)
    .join(", ");

  const body = (
    <span className="min-w-0 flex-1">
      <span className="flex items-center gap-1 font-mono text-[12px] font-semibold">
        {isRamp ? <ArrowUpFromLine className="h-3.5 w-3.5 shrink-0 opacity-80" aria-hidden /> : null}
        <span className="truncate" title={code}>
          {code}
        </span>
      </span>
      {linePrimary ? (
        <span
          className="mt-0.5 block truncate text-[11px] leading-tight"
          title={linePrimaryTitle ?? linePrimary}
        >
          {linePrimary}
        </span>
      ) : null}
      {lineSecondary ? (
        <span
          className={`mt-0.5 block truncate font-mono text-[11px] tabular-nums leading-tight ${
            tile.state === "over_time" ? "font-bold" : ""
          }`}
          title={lineSecondary}
        >
          {lineSecondary}
        </span>
      ) : null}
    </span>
  );

  const shell = `flex h-full w-full items-center gap-2 rounded-md px-1.5 py-1 ${dockTileClass(tile.state)}`;

  if (clickable && openNumber && onOpen) {
    return (
      <button
        type="button"
        className={`${shell} text-left ${cabinaFocus}`}
        aria-label={aria}
        onClick={() => onOpen(openNumber)}
      >
        {body}
      </button>
    );
  }

  return (
    <div className={shell} role="group" aria-label={aria || undefined}>
      {body}
    </div>
  );
}
