"use client";

import { formatSiteTime } from "@/features/yms/model/format";
import type { AvailableSlot } from "@/features/yms/model/types";
import { Field } from "@/shared/ui/field";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type DockTimeStepperProps = {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  slots: AvailableSlot[];
  /** Mientras carga no se muestra el mensaje de "sin horarios". */
  loading?: boolean;
  value: string | null;
  timeZone: string;
  locale: string;
  emptyLabel: string;
  onChange: (startAt: string) => void;
};

export function DockTimeStepper({
  id,
  label,
  hint,
  error,
  slots,
  loading = false,
  value,
  timeZone,
  locale,
  emptyLabel,
  onChange,
}: DockTimeStepperProps) {
  return (
    <Field id={id} label={label} hint={hint} error={error} required>
      {loading ? (
        <div className="h-8 animate-pulse rounded-lg bg-cabina-s3" aria-hidden />
      ) : slots.length === 0 ? (
        <p className="rounded-lg border border-cabina-b2 bg-cabina-s2 px-3 py-2 text-[13px] text-cabina-t2">
          {emptyLabel}
        </p>
      ) : (
        <select
          id={id}
          value={value ?? ""}
          onChange={(event) => onChange(event.target.value)}
          className={`h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`}
        >
          <option value="" disabled>
            —
          </option>
          {slots.map((slot) => (
            <option key={slot.start_at} value={slot.start_at}>
              {formatSiteTime(slot.start_at, timeZone, locale)}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
