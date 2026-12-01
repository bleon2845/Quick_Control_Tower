"use client";

import { RefreshCw } from "lucide-react";
import { formatRelativeTime } from "@/lib/formatRelativeTime";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";

type SectionRefreshProps = {
  title: string;
  updatedAt?: number | null;
  refreshing?: boolean;
  onRefresh?: () => void;
};

export function SectionRefresh({ title, updatedAt, refreshing = false, onRefresh }: SectionRefreshProps) {
  const { t } = useTranslation();
  if (updatedAt == null && !onRefresh) return null;
  return (
    <span className="flex items-center gap-2">
      {updatedAt != null ? (
        <span className="text-[11px] tabular-nums text-cabina-t2">
          {t("finance.board.updated").replace("{when}", formatRelativeTime(updatedAt))}
        </span>
      ) : null}
      {onRefresh ? (
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label={t("finance.board.refreshSection").replace("{title}", title)}
          className={`inline-flex h-6 items-center gap-1 rounded-md border border-cabina-b1 bg-cabina-s1 px-2 text-[11px] font-medium text-cabina-t2 disabled:opacity-50 ${cabinaFocus}`}
        >
          <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} aria-hidden />
          {t("finance.board.refresh")}
        </button>
      ) : null}
    </span>
  );
}
