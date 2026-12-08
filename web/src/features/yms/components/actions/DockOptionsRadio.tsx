"use client";

import { ArrowUpFromLine } from "lucide-react";
import { useEffect, useRef } from "react";
import {
  handleRadiogroupKeyDown,
  radiogroupTabIndex,
} from "@/features/yms/model/radiogroup-keyboard";
import { fillTemplate } from "@/features/yms/model/format";
import type { DockOption } from "@/features/yms/model/types";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type DockOptionsRadioProps = {
  options: DockOption[];
  value: number | null;
  preferredId?: number | null;
  onChange: (dockId: number) => void;
};

function isSelectable(option: DockOption): boolean {
  return option.available;
}

function statusLabel(option: DockOption, t: (key: string) => string): string {
  if (option.available) return t("yms.actions.dockAvailable");
  if (option.busy_with) {
    return fillTemplate(t("yms.actions.atDockBusy"), { number: option.busy_with });
  }
  if (!option.is_active) return t("yms.actions.dockOutOfService");
  return t("yms.actions.dockNoInbound");
}

export function DockOptionsRadio({
  options,
  value,
  preferredId,
  onChange,
}: DockOptionsRadioProps) {
  const { t } = useTranslation();
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const selectedIndex = options.findIndex((option) => option.dock_id === value);
  const tabStopIndex =
    selectedIndex >= 0 ? selectedIndex : options.findIndex(isSelectable);

  useEffect(() => {
    if (value != null) return;
    const preferred = options.find(
      (option) => option.dock_id === preferredId && isSelectable(option),
    );
    const next = preferred ?? options.find(isSelectable);
    if (next) onChange(next.dock_id);
  }, [onChange, options, preferredId, value]);

  return (
    <div
      role="radiogroup"
      aria-label={t("yms.actions.selectDock")}
      className="grid gap-2 sm:grid-cols-2"
    >
      {options.map((option, index) => {
        const checked = option.dock_id === value;
        const enabled = isSelectable(option);
        return (
          <button
            key={option.dock_id}
            ref={(node) => {
              refs.current[index] = node;
            }}
            type="button"
            role="radio"
            aria-checked={checked}
            disabled={!enabled}
            tabIndex={
              enabled
                ? radiogroupTabIndex(index, tabStopIndex, tabStopIndex >= 0)
                : -1
            }
            onClick={() => onChange(option.dock_id)}
            onKeyDown={(event) =>
              handleRadiogroupKeyDown(
                event,
                index,
                options.length,
                (next) => {
                  const step = next === (index + 1) % options.length ? 1 : -1;
                  let candidate = next;
                  for (let offset = 0; offset < options.length; offset += 1) {
                    if (isSelectable(options[candidate])) {
                      refs.current[candidate]?.focus();
                      return;
                    }
                    candidate = (candidate + step + options.length) % options.length;
                  }
                },
                (next) => {
                  const candidate = options[next];
                  if (candidate && isSelectable(candidate)) onChange(candidate.dock_id);
                },
              )
            }
            className={`rounded-lg border p-3 text-left ${cabinaFocus} ${
              checked
                ? "border-cabina-y bg-cabina-y-soft"
                : "border-cabina-b2 bg-cabina-s1 hover:bg-cabina-s2"
            } disabled:cursor-not-allowed disabled:bg-cabina-s3 disabled:text-cabina-t2`}
          >
            <span className="flex items-center gap-1.5 font-mono text-[13px] font-semibold text-cabina-t1">
              {option.kind === "ramp" ? (
                <ArrowUpFromLine
                  className="h-3.5 w-3.5 shrink-0 text-cabina-t2"
                  aria-hidden
                />
              ) : null}
              {option.code}
            </span>
            <span
              className={`mt-1 inline-block rounded px-1.5 py-0.5 text-[11px] ${
                option.busy_with
                  ? "bg-th-bg text-th-tx"
                  : enabled
                    ? "bg-[var(--wash-pos)] text-cabina-pos"
                    : "bg-cabina-s3 text-cabina-t2"
              }`}
            >
              {statusLabel(option, t)}
            </span>
          </button>
        );
      })}
    </div>
  );
}
