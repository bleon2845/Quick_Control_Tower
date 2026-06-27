"use client";

import { RefreshCw } from "lucide-react";
import { formatRelativeTime } from "@/lib/formatRelativeTime";

type KpiSectionHeaderProps = {
  title: string;
  updatedAt?: number | null;
  onRefresh?: () => void;
  refreshing?: boolean;
};

export default function KpiSectionHeader({
  title,
  updatedAt,
  onRefresh,
  refreshing,
}: KpiSectionHeaderProps) {
  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      <div className="flex items-center gap-2">
        {updatedAt != null && (
          <span className="text-[10px] tabular-nums text-quick-gray-light">
            Updated {formatRelativeTime(updatedAt)}
          </span>
        )}
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1 rounded-md border border-white/10 px-2 py-0.5 text-[10px] font-medium text-quick-gray-light transition hover:border-quick-yellow/30 hover:text-white disabled:opacity-50"
            title={`Refresh ${title}`}
          >
            <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} />
            Refresh
          </button>
        )}
      </div>
    </div>
  );
}
