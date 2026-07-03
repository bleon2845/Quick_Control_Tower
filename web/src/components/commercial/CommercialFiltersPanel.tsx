"use client";

import { RefreshCw } from "lucide-react";
import type { CommercialMeta } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatRelativeTime } from "@/lib/formatRelativeTime";

type Props = {
  meta: CommercialMeta | null | undefined;
  onRefresh: () => void;
  loading?: boolean;
  updatedAt?: number | null;
};

export default function CommercialFiltersPanel({ meta, onRefresh, loading, updatedAt }: Props) {
  const { t } = useTranslation();

  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      {meta?.dataStatus?.message && meta.dataStatus.message !== "OK" ? (
        <p className="text-xs text-quick-gray-light">{meta.dataStatus.message}</p>
      ) : (
        <span />
      )}
      <div className="ml-auto flex items-center gap-3">
          {updatedAt != null && (
            <span className="text-[10px] tabular-nums text-quick-gray-light">
              Updated {formatRelativeTime(updatedAt)}
            </span>
          )}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-1.5 text-xs font-medium text-quick-gray-light transition hover:border-quick-yellow/30 hover:text-white disabled:opacity-50"
            title={t("commercial.refresh")}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            {t("commercial.refresh")}
          </button>
      </div>
    </div>
  );
}
