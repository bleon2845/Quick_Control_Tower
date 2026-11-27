"use client";

import { useEffect } from "react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { cabinaFocus } from "@/shared/ui/kpi-card";
import type { FinanceMeta } from "@/types/finance";

type FinanceFiltersBarProps = {
  meta: FinanceMeta | null | undefined;
  year: number;
  month: number;
  businessLine: string;
  showBusinessLine?: boolean;
  client?: string;
  clientOptions?: string[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onChange: (next: { year?: number; month?: number; businessLine?: string; warehouseClient?: string }) => void;
  status?: string | null;
};

const selectClass = `h-8 w-full rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] text-cabina-t1 ${cabinaFocus}`;

export function FinanceFiltersBar({
  meta,
  year,
  month,
  businessLine,
  showBusinessLine = true,
  client,
  clientOptions,
  open,
  onOpenChange,
  onChange,
  status,
}: FinanceFiltersBarProps) {
  const { t } = useTranslation();
  const periods = meta?.periods ?? [];
  const businessLines = meta?.businessLines ?? ["All"];
  const currentLabel = periods.find((period) => period.year === year && period.month === month)?.label ?? `${month}/${year}`;

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onOpenChange(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  return (
    <div className="mb-4">
      <button
        type="button"
        className={`mb-2 h-8 rounded-lg border border-cabina-b2 bg-cabina-s1 px-3 text-[13px] font-medium text-cabina-t1 ${cabinaFocus}`}
        aria-expanded={open}
        onClick={() => onOpenChange(!open)}
      >
        {t("finance.filters")}
      </button>
      {status ? <p className="mb-3 text-[12.5px] text-cabina-t2">{status}</p> : null}
      {open ? (
        <div className={`grid grid-cols-1 gap-3 ${showBusinessLine && clientOptions ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
          <label className="block text-[13px] font-semibold text-cabina-t2">
            {t("finance.analysisMonth")}
            <select
              className={`mt-1 ${selectClass}`}
              value={currentLabel}
              onChange={(event) => {
                const match = periods.find((period) => period.label === event.target.value);
                if (match) onChange({ year: match.year, month: match.month });
              }}
            >
              {periods.length === 0 ? <option value={currentLabel}>{currentLabel}</option> : null}
              {periods.map((period) => (
                <option key={period.label} value={period.label}>
                  {period.label}
                </option>
              ))}
            </select>
          </label>
          {showBusinessLine ? (
          <label className="block text-[13px] font-semibold text-cabina-t2">
            {t("finance.businessLine")}
            <select
              className={`mt-1 ${selectClass}`}
              value={businessLine}
              onChange={(event) => onChange({ businessLine: event.target.value })}
            >
              {businessLines.map((line) => (
                <option key={line} value={line}>
                  {line}
                </option>
              ))}
            </select>
          </label>
          ) : null}
          {clientOptions ? (
            <label className="block text-[13px] font-semibold text-cabina-t2">
              {t("finance.warehouseClientFilter")}
              <select
                className={`mt-1 ${selectClass}`}
                value={client ?? "All"}
                onChange={(event) => onChange({ warehouseClient: event.target.value })}
              >
                {clientOptions.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
