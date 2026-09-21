"use client";

import { useTranslation } from "@/i18n/LanguageProvider";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

type OperationalOverviewClientFilterProps = {
  clients: string[];
  value: string;
  onChange: (client: string) => void;
  disabled?: boolean;
  lastSyncAt?: string | null;
};

export default function OperationalOverviewClientFilter({
  clients,
  value,
  onChange,
  disabled,
  lastSyncAt,
}: OperationalOverviewClientFilterProps) {
  const { t, locale } = useTranslation();
  const options = clients.length > 0 ? clients : ["All"];
  const singleClient = options.length === 1;
  const lastSyncLabel = formatLastSyncDateTime(lastSyncAt, locale);

  return (
    <div className="glass-card mb-6 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-quick-yellow">
          {t("operationalOverview.filters")}
        </h2>
        {lastSyncLabel ? (
          <span className="text-[10px] tabular-nums text-quick-gray-light">
            {t("operationalOverview.lastSync")}: {lastSyncLabel}
          </span>
        ) : null}
      </div>

      <div>
        <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-quick-gray-light">
          {t("operationalOverview.clientFilterLabel")}
        </label>
        {singleClient ? (
          <input
            type="text"
            value={options[0]}
            disabled
            className="w-full max-w-xs rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-white"
          />
        ) : (
          <select
            value={value}
            onChange={(event) => onChange(event.target.value)}
            disabled={disabled}
            className="w-full max-w-xs rounded-lg border border-white/10 bg-quick-black/60 px-3 py-2 text-sm text-white disabled:opacity-50"
          >
            {options.map((client) => (
              <option key={client} value={client}>
                {client}
              </option>
            ))}
          </select>
        )}
      </div>
    </div>
  );
}
