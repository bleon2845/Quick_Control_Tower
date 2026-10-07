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
      <h3 className="font-serif text-[20px] font-normal text-ledger-ink">{title}</h3>
      <div className="flex items-center gap-2">
        {updatedAt != null && (
          <span className="text-[10px] tabular-nums text-ledger-ink-3">
            Updated {formatRelativeTime(updatedAt)}
          </span>
        )}
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1 rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-0.5 text-[10px] font-medium text-ledger-ink-2 transition hover:border-ledger-ink hover:text-ledger-ink disabled:opacity-50"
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
