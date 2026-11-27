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
                className={`group relative flex min-w-0 flex-1 flex-col rounded-[6px] border bg-cabina-s2 p-4 text-left transition-colors ${
                  isOpen
                    ? "z-30 border-cabina-t1"
                    : "z-0 border-cabina-b1 hover:border-cabina-t1"
                }`}
                aria-expanded={isOpen}
              >
                <div className="flex items-start justify-between gap-2">
                  <div
                    className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] ${
                      isOpen
                        ? "bg-cabina-t1 text-[#FDD402]"
                        : "bg-cabina-s2 text-cabina-t2"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                  </div>
                  <ChevronRight
                    className={`h-4 w-4 shrink-0 text-cabina-t3 transition-transform duration-300 ${
                      isOpen ? "rotate-90 text-cabina-t1" : ""
                    }`}
                  />
                </div>

                <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-cabina-t2">
                  {step.label}
                </p>

                <div className="mt-2 space-y-1 text-sm text-cabina-t2">
                  <p>
                    Avg:{" "}
                    <span className="font-semibold text-cabina-t1">
                      {formatDecimal(metric?.avg_days, 2)}d
                    </span>{" "}
                    ({formatDecimal(metric?.avg_hours, 1)}h)
                  </p>
                  <p>
                    Median:{" "}
                    <span className="font-semibold text-cabina-t1">
                      {formatDecimal(metric?.median_days, 2)}d
                    </span>{" "}
                    ({formatDecimal(metric?.median_hours, 1)}h)
                  </p>
                </div>

                {isOpen && (
                  <div className="absolute left-0 right-0 top-full z-40 mt-2">
                    <div className="rounded-[6px] border border-cabina-b1 bg-cabina-s1 p-3 shadow-card">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
                        How it is measured
                      </p>
                      <p className="mt-2 text-xs leading-relaxed text-cabina-t2">
                        <span className="font-medium text-cabina-t1">{step.fromDate}</span>
                        {" → "}
                        <span className="font-medium text-cabina-t1">{step.toDate}</span>
                      </p>
                      <p className="mt-2 text-xs leading-relaxed text-cabina-t2">
                        {step.description}
                      </p>
                    </div>
                  </div>
                )}
              </button>

              {index < STREAM_STEPS.length - 1 && (
                <div className="flex w-10 shrink-0 flex-col items-center justify-center self-start mt-12 gap-1">
                  <span className="text-[10px] font-semibold tabular-nums text-cabina-t1">
                    {formatDecimal(metric?.avg_days, 1)}d
                  </span>
                  <div className="h-0.5 w-full rounded-full bg-cabina-t1" />
                </div>
              )}
            </Fragment>
          );
        })}
      </div>
    </div>
  );
});
