"use client";

import { Fragment, memo, useState } from "react";
import type { LucideIcon } from "lucide-react";
import { ChevronRight, ClipboardList, Clock, Package, Truck } from "lucide-react";
import { formatDecimal } from "@/lib/kpiFormat";
import type { ProcessMetric } from "@/types/kpi";

type StreamKey =
  | "time_start_operation"
  | "time_picking"
  | "time_stage"
  | "time_process_complete";

type StreamStep = {
  key: StreamKey;
  label: string;
  icon: LucideIcon;
  fromDate: string;
  toDate: string;
  description: string;
};

const STREAM_STEPS: StreamStep[] = [
  {
    key: "time_start_operation",
    label: "Operation Start Time",
    icon: Clock,
    fromDate: "Order Date",
    toDate: "Picking Start Time",
    description:
      "Elapsed business time from when the order is created until picking starts. Weekends and US holidays are excluded.",
  },
  {
    key: "time_picking",
    label: "Picking Time",
    icon: ClipboardList,
    fromDate: "Picking Start Time",
    toDate: "Picking Finish Time",
    description:
      "Elapsed business time during active picking. If Picking Finish Time is missing, Despatch Date is used as fallback.",
  },
  {
    key: "time_stage",
    label: "Stage Time",
    icon: Package,
    fromDate: "Picking Finish Time",
    toDate: "Despatch Date",
    description:
      "Elapsed business time from the effective picking finish (or despatch fallback) until the order is despatched.",
  },
  {
    key: "time_process_complete",
    label: "Total Processing Time",
    icon: Truck,
    fromDate: "Order Date",
    toDate: "Despatch Date",
    description:
      "End-to-end business time for the full outbound process on DESPATCHED orders, from creation through despatch.",
  },
];

type ValueStreamMapProps = {
  metrics: Record<string, ProcessMetric>;
};

export default memo(function ValueStreamMap({ metrics }: ValueStreamMapProps) {
  const [expanded, setExpanded] = useState<StreamKey | null>(null);

  const toggle = (key: StreamKey) => {
    setExpanded((prev) => (prev === key ? null : key));
  };

  return (
    <div className="relative overflow-x-auto overflow-y-visible py-3">
      <div className="flex min-w-[880px] items-start gap-0 lg:min-w-0">
        {STREAM_STEPS.map((step, index) => {
          const metric = metrics[step.key];
          const isOpen = expanded === step.key;
          const Icon = step.icon;

          return (
            <Fragment key={step.key}>
              <button
                type="button"
                onClick={() => toggle(step.key)}
                className={`group relative flex min-w-0 flex-1 flex-col rounded-xl border p-4 text-left transition-all duration-300 ${
                  isOpen
                    ? "z-30 border-quick-yellow/60 bg-quick-yellow/10 shadow-xl shadow-black/40 ring-2 ring-quick-yellow/30"
                    : "z-0 border-white/10 bg-quick-black/40 hover:border-quick-yellow/30 hover:bg-white/5"
                }`}
                aria-expanded={isOpen}
              >
                <div className="flex items-start justify-between gap-2">
                  <div
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg transition-all duration-300 ${
                      isOpen
                        ? "scale-110 bg-quick-yellow text-quick-black"
                        : "bg-white/10 text-quick-yellow group-hover:scale-105"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <ChevronRight
                    className={`h-4 w-4 shrink-0 text-quick-gray-light transition-transform duration-300 ${
                      isOpen ? "rotate-90 text-quick-yellow" : "group-hover:text-white"
                    }`}
                  />
                </div>

                <p className="mt-3 text-[10px] font-semibold uppercase tracking-widest text-quick-yellow">
                  {step.label}
                </p>

                <div className="mt-2 space-y-1 text-sm text-quick-gray-light">
                  <p>
                    Avg:{" "}
                    <span className="font-semibold text-white">
                      {formatDecimal(metric?.avg_days, 2)}d
                    </span>{" "}
                    ({formatDecimal(metric?.avg_hours, 1)}h)
                  </p>
                  <p>
                    Median:{" "}
                    <span className="font-semibold text-white">
                      {formatDecimal(metric?.median_days, 2)}d
                    </span>{" "}
                    ({formatDecimal(metric?.median_hours, 1)}h)
                  </p>
                </div>

                <div
                  className={`grid transition-all duration-300 ease-in-out ${
                    isOpen ? "mt-3 grid-rows-[1fr] opacity-100" : "mt-0 grid-rows-[0fr] opacity-0"
                  }`}
                >
                  <div className="overflow-hidden">
                    <div className="rounded-lg border border-quick-yellow/20 bg-quick-black/60 p-3 transition-opacity duration-300">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-quick-yellow">
                        How it is measured
                      </p>
                      <p className="mt-2 text-xs leading-relaxed text-quick-gray-light">
                        <span className="font-medium text-white">{step.fromDate}</span>
                        {" → "}
                        <span className="font-medium text-white">{step.toDate}</span>
                      </p>
                      <p className="mt-2 text-xs leading-relaxed text-quick-gray-light">
                        {step.description}
                      </p>
                    </div>
                  </div>
                </div>
              </button>

              {index < STREAM_STEPS.length - 1 && (
                <div className="flex w-6 shrink-0 items-center justify-center self-center pt-12">
                  <div
                    className={`h-0.5 w-full rounded-full ${
                      index === 2 ? "bg-red-400/50" : "bg-emerald-400/50"
                    }`}
                  />
                </div>
              )}
            </Fragment>
          );
        })}
      </div>
    </div>
  );
});
