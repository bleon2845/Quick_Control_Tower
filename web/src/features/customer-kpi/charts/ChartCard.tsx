"use client";

import { cloneElement, isValidElement, useRef, type ReactElement, type ReactNode } from "react";
import { BarChart3, Download } from "lucide-react";
import type { ChartExportHandle } from "@/features/customer-kpi/charts/EChart";

type ChartEmptyStateProps = {
  message: string;
  hint?: string;
  onResetFilters?: () => void;
};

export default function ChartEmptyState({ message, hint, onResetFilters }: ChartEmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[6px] border border-dashed border-cabina-b1 bg-cabina-s2 px-6 py-10 text-center">
      <BarChart3 className="mb-3 h-8 w-8 text-cabina-t3" strokeWidth={1.75} aria-hidden />
      <p className="text-sm font-medium text-cabina-t1">{message}</p>
      {hint && <p className="mt-2 max-w-md text-xs text-cabina-t2">{hint}</p>}
      {onResetFilters && (
        <button
          type="button"
          onClick={onResetFilters}
          className="mt-4 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-3 py-1.5 text-xs font-semibold text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1"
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
      className={`flex flex-col overflow-hidden rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card ${fillHeight ? "h-full" : ""} ${className}`}
    >
      <div
        className={`flex flex-wrap items-start justify-between gap-2 border-b border-cabina-b1 px-4 ${
          fillHeight ? "py-2" : "py-3"
        }`}
      >
        <div className="min-w-0">
          <h3 className="text-[13.5px] font-semibold text-cabina-t1">
            {title}
          </h3>
          {subtitle && (
            <p className="mt-0.5 text-xs text-cabina-t2">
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
              className="inline-flex shrink-0 items-center gap-1.5 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1"
              aria-label="Export chart as PNG"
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
