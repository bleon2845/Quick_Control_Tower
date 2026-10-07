"use client";

import { Filter, Users } from "lucide-react";
import { useTranslation } from "@/i18n/LanguageProvider";
import { formatLastSyncDateTime } from "@/lib/formatLastSync";

type OperationalOverviewClientFilterProps = {
  clients: string[];
  value: string;
  onChange: (client: string) => void;
  disabled?: boolean;
  lastSyncAt?: string | null;
};

const fieldClass =
  "w-full max-w-xs rounded-[6px] border border-ledger-rule bg-ledger-surface px-3 py-2 text-sm text-ledger-ink outline-none focus:border-ledger-ink disabled:cursor-not-allowed disabled:opacity-50";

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
    <div className="mb-6 border-b border-ledger-rule border-t-[2px] border-t-ledger-ink py-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="inline-flex items-center gap-2 text-sm font-semibold text-ledger-ink">
          <Filter className="h-4 w-4" strokeWidth={1.75} aria-hidden />
          {t("operationalOverview.filters")}
        </h2>
        {lastSyncLabel ? (
          <span className="inline-flex items-center gap-2 text-[11.5px] tabular-nums text-ledger-ink-3">
            <span className="h-1.5 w-1.5 rounded-full bg-ledger-pos" aria-hidden />
            {t("operationalOverview.lastSync")}: {lastSyncLabel}
          </span>
        ) : null}
      </div>

      <div>
        <label className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-ledger-ink-2">
          <Users className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden />
          {t("operationalOverview.clientFilterLabel")}
        </label>
        {singleClient ? (
          <input type="text" value={options[0]} disabled className={fieldClass} />
        ) : (
          <select
            value={value}
            onChange={(event) => onChange(event.target.value)}
            disabled={disabled}
            className={fieldClass}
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
