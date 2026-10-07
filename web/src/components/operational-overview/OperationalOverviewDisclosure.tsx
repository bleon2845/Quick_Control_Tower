"use client";

import { useState, type ReactNode } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

type OperationalOverviewDisclosureProps = {
  title: string;
  icon?: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  tone?: "sky" | "yellow";
};

export default function OperationalOverviewDisclosure({
  title,
  icon,
  children,
  defaultOpen = false,
}: OperationalOverviewDisclosureProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="mb-8 overflow-hidden rounded-[6px] border border-ledger-rule border-l-[3px] border-l-ledger-ink bg-ledger-surface">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left sm:px-5 sm:py-4"
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          {icon ? <span className="shrink-0 text-ledger-ink">{icon}</span> : null}
          <span className="font-semibold text-ledger-ink">{title}</span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.75} aria-hidden />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-ledger-ink-2" strokeWidth={1.75} aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-2 border-t border-ledger-rule-soft px-4 pb-4 pt-3 text-[13px] text-ledger-ink-2 sm:px-5 sm:pb-5">
          {children}
        </div>
      ) : null}
    </div>
  );
}
