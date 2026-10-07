"use client";

import type { CSSProperties } from "react";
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
      <div
        className="mb-4 flex flex-wrap items-end justify-between gap-2 pb-2"
        style={{
          borderTop: "var(--section-title-border-top, none)",
          borderBottom: "var(--section-title-border-bottom, 1px solid rgba(253, 212, 2, 0.2))",
          paddingTop: "var(--section-title-padding-top, 0px)",
        }}
      >
        <h2
          className="sm:text-lg"
          style={{
            color: "var(--section-title-color, #FDD402)",
            fontFamily: "var(--section-title-font, var(--font-outfit), system-ui, sans-serif)",
            fontSize: "var(--section-title-size, 1rem)",
            fontWeight: "var(--section-title-weight, 700)" as CSSProperties["fontWeight"],
            letterSpacing: "var(--section-title-tracking, 0.025em)",
            textTransform: "var(--section-title-transform, uppercase)" as CSSProperties["textTransform"],
          }}
        >
          {title}
        </h2>
        {(updatedAt != null || onRefresh) && (
          <div className="flex items-center gap-2">
            {updatedAt != null && (
              <span
                className="text-[10px] tabular-nums"
                style={{ color: "var(--section-updated-color, #888888)" }}
              >
                Updated {formatRelativeTime(updatedAt)}
              </span>
            )}
            {onRefresh && (
              <button
                type="button"
                onClick={onRefresh}
                disabled={refreshing}
                className="inline-flex items-center gap-1 rounded-[3px] border px-2 py-0.5 text-[10px] font-medium transition disabled:opacity-50"
                style={{
                  borderColor: "var(--section-refresh-border, rgba(255, 255, 255, 0.1))",
                  color: "var(--section-refresh-color, #888888)",
                }}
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
