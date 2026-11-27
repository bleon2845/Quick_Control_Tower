"use client";

import { useState, type ReactNode } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type Props = {
  title: string;
  icon?: ReactNode;
  children: ReactNode;
};

export function OverviewDisclosure({ title, icon, children }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mb-8 overflow-hidden rounded-xl border border-cabina-b1 border-l-[3px] border-l-cabina-t1 bg-cabina-s1 shadow-card">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className={`flex w-full items-center justify-between gap-3 px-4 py-3 text-left ${cabinaFocus}`}
        aria-expanded={open}
      >
        <span className="flex min-w-0 items-center gap-3">
          {icon ? <span className="shrink-0 text-cabina-t1">{icon}</span> : null}
          <span className="font-semibold text-cabina-t1">{title}</span>
        </span>
        {open ? <ChevronUp className="h-4 w-4 shrink-0 text-cabina-t2" aria-hidden /> : <ChevronDown className="h-4 w-4 shrink-0 text-cabina-t2" aria-hidden />}
      </button>
      {open ? <div className="space-y-2 border-t border-cabina-b1 px-4 pb-4 pt-3 text-[13px] text-cabina-t2">{children}</div> : null}
    </div>
  );
}
