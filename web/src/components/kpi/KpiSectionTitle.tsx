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
      <div className="mb-4 flex flex-wrap items-end justify-between gap-2 border-t-2 border-ledger-ink pt-3">
        <h2 className="font-serif text-[20px] font-normal text-ledger-ink">
          {title}
        </h2>
        {(updatedAt != null || onRefresh) && (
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
