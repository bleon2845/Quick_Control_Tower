"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";

const WEEKDAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

type DatePickerFieldProps = {
  label: string;
  value: string | null;
  onChange: (value: string | null) => void;
  optional?: boolean;
};

export function toIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function todayIsoDate(): string {
  return toIsoDate(new Date());
}

function parseIsoDate(value: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(year, month - 1, day);
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    return null;
  }
  return date;
}

function formatDisplay(value: string | null): string {
  const date = value ? parseIsoDate(value) : null;
  if (!date) return "";
  const day = String(date.getDate()).padStart(2, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  return `${day} / ${month} / ${date.getFullYear()}`;
}

function monthLabel(year: number, month: number): string {
  return new Date(year, month, 1).toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

export default function DatePickerField({ label, value, onChange, optional = false }: DatePickerFieldProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const selected = value ? parseIsoDate(value) : null;
  const initial = selected ?? new Date();
  const [viewYear, setViewYear] = useState(initial.getFullYear());
  const [viewMonth, setViewMonth] = useState(initial.getMonth());

  useEffect(() => {
    if (!open) return;
    const next = selected ?? new Date();
    setViewYear(next.getFullYear());
    setViewMonth(next.getMonth());
  }, [open, value]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const cells = useMemo(() => {
    const firstWeekday = new Date(viewYear, viewMonth, 1).getDay();
    const days = new Date(viewYear, viewMonth + 1, 0).getDate();
    const leading = Array.from({ length: firstWeekday }, () => null);
    const monthDays = Array.from({ length: days }, (_, index) => index + 1);
    return [...leading, ...monthDays];
  }, [viewMonth, viewYear]);

  const today = todayIsoDate();

  const shiftMonth = (delta: number) => {
    const next = new Date(viewYear, viewMonth + delta, 1);
    setViewYear(next.getFullYear());
    setViewMonth(next.getMonth());
  };

  return (
    <div ref={rootRef} className="relative">
      <p className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">{label}</p>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-haspopup="dialog"
        className="flex w-full items-center justify-between rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2.5 text-left text-sm text-ledger-ink outline-none transition hover:border-ledger-ink focus:border-ledger-ink focus:ring-2 focus:ring-ledger-mid-bar/40"
      >
        <span className={value ? "text-ledger-ink" : "text-ledger-ink-3"}>
          {formatDisplay(value) || "dd / mm / yyyy"}
        </span>
        <Calendar className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.75} />
      </button>

      {open && (
        <div
          role="dialog"
          className="absolute z-30 mt-2 w-[280px] rounded-[6px] border border-ledger-rule bg-ledger-surface p-3 shadow-[0_1px_2px_rgba(28,27,25,0.05)]"
        >
          <div className="mb-2 flex items-center justify-between">
            <button
              type="button"
              onClick={() => shiftMonth(-1)}
              className="rounded-[6px] p-1 text-ledger-ink-2 transition hover:bg-ledger-neutral-bg hover:text-ledger-ink"
              aria-label="Previous month"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <p className="text-sm font-semibold text-ledger-ink">{monthLabel(viewYear, viewMonth)}</p>
            <button
              type="button"
              onClick={() => shiftMonth(1)}
              className="rounded-[6px] p-1 text-ledger-ink-2 transition hover:bg-ledger-neutral-bg hover:text-ledger-ink"
              aria-label="Next month"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <div className="grid grid-cols-7 gap-1 text-center">
            {WEEKDAYS.map((day) => (
              <span key={day} className="py-1 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-3">
                {day}
              </span>
            ))}
            {cells.map((day, index) => {
              if (day == null) {
                return <span key={`empty-${index}`} />;
              }
              const iso = toIsoDate(new Date(viewYear, viewMonth, day));
              const isSelected = iso === value;
              const isToday = iso === today;
              return (
                <button
                  key={iso}
                  type="button"
                  onClick={() => {
                    onChange(iso);
                    setOpen(false);
                  }}
                  className={`h-8 rounded-md text-xs font-medium transition ${
                    isSelected
                      ? "bg-ledger-ink text-[#F4F1E8]"
                      : isToday
                        ? "border border-ledger-ink text-ledger-ink"
                        : "text-ledger-ink-2 hover:bg-ledger-neutral-bg"
                  }`}
                >
                  {day}
                </button>
              );
            })}
          </div>
          {optional && (
            <button
              type="button"
              onClick={() => {
                onChange(null);
                setOpen(false);
              }}
              className="mt-2 w-full rounded-[6px] px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-ledger-ink-3 transition hover:bg-ledger-neutral-bg hover:text-ledger-ink"
            >
              Clear
            </button>
          )}
        </div>
      )}
    </div>
  );
}
