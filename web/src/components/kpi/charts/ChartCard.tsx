"use client";

import { cloneElement, isValidElement, useRef, type ReactElement, type ReactNode } from "react";
import { BarChart3, Download } from "lucide-react";
import type { ChartExportHandle } from "@/components/kpi/charts/EChart";

type ChartEmptyStateProps = {
  message: string;
  hint?: string;
  onResetFilters?: () => void;
};

export default function ChartEmptyState({ message, hint, onResetFilters }: ChartEmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-white/10 bg-quick-black/30 px-6 py-10 text-center">
      <BarChart3 className="mb-3 h-8 w-8 text-quick-gray-light/50" aria-hidden />
      <p className="text-sm font-medium text-white">{message}</p>
      {hint && <p className="mt-2 max-w-md text-xs text-quick-gray-light">{hint}</p>}
      {onResetFilters && (
        <button
          type="button"
          onClick={onResetFilters}
          className="mt-4 rounded-lg border border-quick-yellow/30 px-3 py-1.5 text-xs font-semibold text-quick-yellow transition hover:bg-quick-yellow/10"
        >
          Reset filters
        </button>
      )}
    </div>
  );
}

type ChartCardProps = {
  title: string;
  subtitle?: string;
  height?: number;
  children: ReactNode;
  empty?: boolean;
  emptyMessage?: string;
  emptyHint?: string;
  onResetFilters?: () => void;
  exportFilename?: string;
  exportRef?: React.RefObject<ChartExportHandle | null>;
  /** Extra controls in the header (e.g. Day/Week/Month grain). */
  headerExtra?: ReactNode;
  className?: string;
  fillHeight?: boolean;
};

export function ChartCard({
  title,
  subtitle,
  height = 320,
  children,
  empty,
  emptyMessage = "No data for the selected filters.",
  emptyHint,
  onResetFilters,
  exportFilename,
  exportRef: externalExportRef,
  headerExtra,
  className = "",
  fillHeight = false,
}: ChartCardProps) {
  const internalExportRef = useRef<ChartExportHandle>(null);
  const exportRef = externalExportRef ?? internalExportRef;
  const canExport = Boolean(exportFilename) && !empty;

  const handleExport = () => {
    if (!exportFilename) return;
    exportRef.current?.exportPng(exportFilename);
  };

  return (
    <div
      className={`glass-card flex flex-col overflow-hidden transition-all duration-300 ease-out ${fillHeight ? "h-full" : ""} ${className}`}
      style={{ borderColor: "var(--chart-card-border, rgba(255, 255, 255, 0.1))" }}
    >
      <div
        className={`flex flex-wrap items-start justify-between gap-2 border-b px-4 ${
          fillHeight ? "py-2" : "py-3"
        }`}
        style={{ borderColor: "var(--chart-card-border, rgba(255, 255, 255, 0.05))" }}
      >
        <div className="min-w-0">
          <h4
            className="font-semibold"
            style={{
              color: "var(--chart-card-title-color, #ffffff)",
              fontSize: "var(--chart-card-title-size, 0.875rem)",
            }}
          >
            {title}
          </h4>
          {subtitle && (
            <p
              className="mt-0.5 text-xs"
              style={{ color: "var(--chart-card-subtitle-color, #888888)" }}
            >
              {subtitle}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {headerExtra}
          {canExport && (
            <button
              type="button"
              onClick={handleExport}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-[3px] border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide transition hover:opacity-80"
              style={{
                borderColor: "var(--section-refresh-border, rgba(255, 255, 255, 0.1))",
                color: "var(--section-refresh-color, #888888)",
              }}
              title="Export chart as PNG"
            >
              <Download className="h-3.5 w-3.5" strokeWidth={1.75} />
              PNG
            </button>
          )}
        </div>
      </div>
      <div
        className={`p-3 transition-opacity duration-300 ${fillHeight ? "flex min-h-0 flex-1 flex-col" : ""}`}
        style={fillHeight ? undefined : { minHeight: height }}
      >
        {empty ? (
          <ChartEmptyState message={emptyMessage} hint={emptyHint} onResetFilters={onResetFilters} />
        ) : (
          <div className={fillHeight ? "h-full min-h-0 flex-1" : undefined}>
            {canExport && isValidElement(children)
              ? cloneElement(children as ReactElement<{ ref?: React.Ref<ChartExportHandle> }>, {
                  ref: exportRef,
                })
              : children}
          </div>
        )}
      </div>
    </div>
  );
}
