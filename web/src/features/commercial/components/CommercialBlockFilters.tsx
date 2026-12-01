"use client";

import type { BlockFilters, CommercialMeta, FreqCode } from "@/types/commercial";
import { useTranslation } from "@/i18n/LanguageProvider";
import {
  commercialFreqLabelKey,
  displayCommercialDayOption,
  displayCommercialMonthOption,
  displayCommercialYearOption,
} from "@/lib/commercialFilterLabels";

type Props = {
  meta: CommercialMeta | null | undefined;
  block: BlockFilters;
  blockKey: "open" | "closed";
  onChange: (next: Partial<BlockFilters>) => void;
  embedded?: boolean;
};

export default function CommercialBlockFilters({ meta, block, blockKey, onChange, embedded }: Props) {
  const { t, locale } = useTranslation();
  const allLabel = t("commercial.allOption");
  const years = meta?.years ?? ["Todos"];
  const months = meta?.months ?? ["Todos"];
  const days = meta?.days ?? ["Todos"];
  const probabilityOptions = meta?.probabilityOptions ?? ["Todos"];
  const freqOptions = meta?.freqOptions ?? [
    { value: "D" as FreqCode, label: "Day" },
    { value: "W" as FreqCode, label: "Week" },
    { value: "M" as FreqCode, label: "Month" },
    { value: "Y" as FreqCode, label: "Year" },
  ];
  const showProbability = blockKey === "open";

  return (
    <div className={embedded ? "mb-6" : "rounded-xl border border-cabina-b1 bg-cabina-s1 shadow-card mb-4 p-4"}>
      <div
        className={`grid grid-cols-1 gap-3 sm:grid-cols-3 ${
          showProbability ? "lg:grid-cols-4" : ""
        }`}
      >
        <FilterSelect
          label={t("commercial.year")}
          value={block.year}
          options={years}
          formatOption={(value) => displayCommercialYearOption(value, locale, allLabel)}
          onChange={(v) => onChange({ year: v })}
        />
        <FilterSelect
          label={t("commercial.month")}
          value={block.month}
          options={months}
          formatOption={(value) => displayCommercialMonthOption(value, locale, allLabel)}
          onChange={(v) => onChange({ month: v })}
        />
        <FilterSelect
          label={t("commercial.day")}
          value={block.day}
          options={days}
          formatOption={(value) => displayCommercialDayOption(value, locale, allLabel)}
          onChange={(v) => onChange({ day: v })}
        />
        {showProbability && (
          <FilterSelect
            label={t("commercial.probability")}
            value={block.probability ?? "Todos"}
            options={probabilityOptions}
            formatOption={(value) =>
              value === "Todos" || value.toLowerCase() === "all"
                ? allLabel
                : `${value}%`
            }
            onChange={(v) => onChange({ probability: v })}
          />
        )}
      </div>
      <div className="mt-3">
        <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
          {t("commercial.temporalView")}
        </p>
        <div className="flex flex-wrap gap-2">
          {freqOptions.map((opt) => (
            <button
              key={`${blockKey}-${opt.value}`}
              type="button"
              onClick={() => onChange({ freq: opt.value })}
              className={`rounded-md px-3 py-1 text-xs font-semibold uppercase transition ${
                block.freq === opt.value
                  ? "bg-quick-yellow text-quick-black"
                  : "border border-white/10 text-cabina-t2 hover:bg-white/5"
              }`}
            >
              {t(`commercial.${commercialFreqLabelKey(opt.value)}`)}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  options,
  formatOption,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  formatOption: (value: string) => string;
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-cabina-t2">
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-cabina-t1"
      >
        {options.map((o) => (
          <option key={o} value={o}>
            {formatOption(o)}
          </option>
        ))}
      </select>
    </div>
  );
}
