"use client";

import { RefreshCw } from "lucide-react";
import { formatRelativeTime } from "@/lib/formatRelativeTime";

type KpiSectionTitleProps = {
  title: string;
  updatedAt?: number | null;
  onRefresh?: () => void;
  refreshing?: boolean;
};

export default function KpiSectionTitle({
  title,
  updatedAt,
  onRefresh,
  refreshing,
}: KpiSectionTitleProps) {
  return (
    <div className="mt-6">
      <div className="mb-2.5 flex h-[30px] items-center gap-2">
        <span className="h-[18px] w-1 shrink-0 rounded-sm bg-cabina-y" aria-hidden />
        <h2 className="shrink-0 truncate text-[17px] font-semibold tracking-[-0.015em] text-cabina-t1">{title}</h2>
        <span className="h-px min-w-4 flex-1 bg-cabina-b2" aria-hidden />
        {(updatedAt != null || onRefresh) && (
          <div className="flex items-center gap-2">
            {updatedAt != null && (
              <span className="text-[10px] tabular-nums text-cabina-t3">
                Updated {formatRelativeTime(updatedAt)}
              </span>
            )}
            {onRefresh && (
              <button
                type="button"
                onClick={onRefresh}
                disabled={refreshing}
                className="inline-flex items-center gap-1 rounded-[6px] border border-cabina-b1 bg-cabina-s1 px-2 py-0.5 text-[10px] font-medium text-cabina-t2 transition hover:border-cabina-t1 hover:text-cabina-t1 disabled:opacity-50"
                title={`Refresh ${title}`}
              >
                <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} strokeWidth={1.75} />
                Refresh
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
