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
      <p className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">{label}</p>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-haspopup="dialog"
        className="flex w-full items-center justify-between rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-2.5 text-left text-sm text-cabina-t1 outline-none transition hover:border-cabina-t1 focus:border-cabina-t1 focus:ring-2 focus-visible:ring-cabina-y"
      >
        <span className={value ? "text-cabina-t1" : "text-cabina-t3"}>
          {formatDisplay(value) || "dd / mm / yyyy"}
        </span>
        <Calendar className="h-4 w-4 shrink-0 text-cabina-t2" strokeWidth={1.75} />
      </button>

      {open && (
        <div
          role="dialog"
          className="absolute z-30 mt-2 w-[280px] rounded-[6px] border border-cabina-b1 bg-cabina-s1 p-3 shadow-card"
        >
          <div className="mb-2 flex items-center justify-between">
            <button
              type="button"
              onClick={() => shiftMonth(-1)}
              className="rounded-[6px] p-1 text-cabina-t2 transition hover:bg-cabina-s2 hover:text-cabina-t1"
              aria-label="Previous month"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <p className="text-sm font-semibold text-cabina-t1">{monthLabel(viewYear, viewMonth)}</p>
            <button
              type="button"
              onClick={() => shiftMonth(1)}
              className="rounded-[6px] p-1 text-cabina-t2 transition hover:bg-cabina-s2 hover:text-cabina-t1"
              aria-label="Next month"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <div className="grid grid-cols-7 gap-1 text-center">
            {WEEKDAYS.map((day) => (
              <span key={day} className="py-1 text-[10px] font-semibold uppercase tracking-wide text-cabina-t3">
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
                      ? "bg-cabina-y text-cabina-on-y"
                      : isToday
                        ? "border border-cabina-t1 text-cabina-t1"
                        : "text-cabina-t2 hover:bg-cabina-s2"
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
              className="mt-2 w-full rounded-[6px] px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-cabina-t3 transition hover:bg-cabina-s2 hover:text-cabina-t1"
            >
              Clear
            </button>
          )}
        </div>
      )}
    </div>
  );
}
