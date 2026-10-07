"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";

type LedgerSelectOption = {
  value: string;
  label: string;
};

type LedgerSelectProps = {
  value: string;
  onChange: (value: string) => void;
  options: LedgerSelectOption[];
  className?: string;
  ariaLabel?: string;
};

export default function LedgerSelect({
  value,
  onChange,
  options,
  className = "",
  ariaLabel,
}: LedgerSelectProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const listId = useId();
  const selected = options.find((option) => option.value === value);

  useEffect(() => {
    if (!open) return;

    const onPointer = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };

    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    const selectedItem = listRef.current?.querySelector<HTMLElement>("[aria-selected='true']");
    selectedItem?.scrollIntoView({ block: "nearest" });

    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={rootRef} className={`relative ${className}`}>
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        aria-label={ariaLabel}
        onClick={() => setOpen((current) => !current)}
        className="flex w-full items-center justify-between gap-2 rounded-[6px] border border-ledger-rule bg-white px-3 py-2 text-left text-sm text-ledger-ink"
      >
        <span className="truncate">{selected?.label ?? ""}</span>
        <ChevronDown className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.75} aria-hidden />
      </button>
      {open ? (
        <ul
          ref={listRef}
          id={listId}
          role="listbox"
          aria-label={ariaLabel}
          className="absolute z-30 mt-1 max-h-60 w-full overflow-auto rounded-[6px] border border-ledger-rule bg-white py-1 shadow-[0_8px_24px_rgba(28,27,25,0.12)]"
        >
          {options.map((option) => {
            const isSelected = option.value === value;
            return (
              <li key={option.value} role="presentation">
                <button
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => {
                    onChange(option.value);
                    setOpen(false);
                  }}
                  className={`block w-full px-3 py-1.5 text-left text-sm text-ledger-ink hover:bg-ledger-neutral-bg ${
                    isSelected ? "bg-ledger-mid-bg font-semibold" : ""
                  }`}
                >
                  {option.label}
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}
