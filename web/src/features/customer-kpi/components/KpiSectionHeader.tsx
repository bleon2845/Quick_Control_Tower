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
      <h3 className="font-plex text-[20px] font-normal text-cabina-t1">{title}</h3>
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
            <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} />
            Refresh
          </button>
        )}
      </div>
    </div>
  );
}
