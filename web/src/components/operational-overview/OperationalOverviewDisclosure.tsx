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

const toneStyles = {
  sky: {
    panel: "border-sky-400/25 bg-sky-500/10",
    icon: "text-sky-300",
  },
  yellow: {
    panel: "border-quick-yellow/25 bg-quick-yellow/5",
    icon: "text-quick-yellow",
  },
} as const;

export default function OperationalOverviewDisclosure({
  title,
  icon,
  children,
  defaultOpen = false,
  tone = "sky",
}: OperationalOverviewDisclosureProps) {
  const [open, setOpen] = useState(defaultOpen);
  const styles = toneStyles[tone];

  return (
    <div className={`mb-8 overflow-hidden rounded-2xl border ${styles.panel}`}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left sm:px-5 sm:py-4"
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          {icon ? <span className={`shrink-0 ${styles.icon}`}>{icon}</span> : null}
          <span className="font-semibold text-white">{title}</span>
        </span>
        {open ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-quick-gray-light" aria-hidden />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-quick-gray-light" aria-hidden />
        )}
      </button>
      {open ? (
        <div className="space-y-2 border-t border-white/10 px-4 pb-4 pt-3 text-sm text-quick-gray-light sm:px-5 sm:pb-5">
          {children}
        </div>
      ) : null}
    </div>
  );
}
