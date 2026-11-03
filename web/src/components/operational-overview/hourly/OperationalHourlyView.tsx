"use client";

import { useQuery } from "@tanstack/react-query";
import { apiGetOperationalOverviewHourly } from "@/lib/api";
import { useTranslation } from "@/i18n/LanguageProvider";
import type { OperationalHourlyView, OperationalOverviewSection } from "@/types/operational-overview";
import { SectionHeading } from "./hourlyFormat";
import OperationalHourlyStatusFlow from "./OperationalHourlyStatusFlow";
import OperationalHourlyChart from "./OperationalHourlyChart";
import OperationalHourlyPriority from "./OperationalHourlyPriority";
import OperationalHourlyPerformance, { OperationalHourlyPickers } from "./OperationalHourlyPerformance";
import OperationalHourlyBook from "./OperationalHourlyBook";
import OperationalHourlyOrdersTable, { OperationalHourlyLead } from "./OperationalHourlyOrdersTable";

type Props = { client: string; enabled: boolean; sections: OperationalOverviewSection[] };

export function OperationalHourlyContent({
  data,
  sections,
}: {
  data: OperationalHourlyView;
  sections: OperationalOverviewSection[];
}) {
  const { t } = useTranslation();

  return (
    <div>
      <OperationalHourlyLead />

      <SectionHeading
        title={t("operationalOverview.hourly.flowTitle")}
        subtitle={t("operationalOverview.hourly.flowSubtitle")}
      />
      <OperationalHourlyStatusFlow data={data} sections={sections} />

      <div className="mt-8 grid gap-3 xl:grid-cols-[minmax(0,1fr)_340px]">
        <OperationalHourlyChart data={data} />
        <OperationalHourlyPriority
          priority={data.priority}
          invalidPickingCount={sections.find((section) => section.key === "finished")?.invalidPicking?.orderCount ?? 0}
        />
      </div>

      <SectionHeading
        title={t("operationalOverview.hourly.performanceTitle")}
        subtitle={t("operationalOverview.hourly.performanceSubtitle")}
      />
      <OperationalHourlyPerformance data={data} />
      <OperationalHourlyPickers
        data={data}
        avgPickingLabel={sections.find((section) => section.key === "finished")?.avgPickingPerOrder?.label ?? null}
      />

      <SectionHeading
        title={t("operationalOverview.hourly.bookTitle")}
        subtitle={t("operationalOverview.hourly.bookSubtitle")}
      />
      <OperationalHourlyBook data={data} />
      <OperationalHourlyOrdersTable sections={sections} />
    </div>
  );
}

export default function OperationalHourlyViewPanel({ client, enabled, sections }: Props) {
  const { t } = useTranslation();
  const query = useQuery({
    queryKey: ["operational-overview", "hourly", client],
    queryFn: ({ signal }) => apiGetOperationalOverviewHourly({ client, signal }),
    enabled,
    staleTime: 60_000,
    refetchInterval: 5 * 60_000,
  });

  if (query.isLoading && !query.data) {
    return (
      <div className="flex min-h-[30vh] items-center justify-center">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-ledger-ink border-t-transparent" />
      </div>
    );
  }

  if (query.error && !query.data) {
    return (
      <div className="rounded-[6px] border border-ledger-neg bg-ledger-neg-bg p-6 text-center">
        <p className="text-sm text-ledger-neg">
          {query.error instanceof Error ? query.error.message : t("operationalOverview.hourly.loadError")}
        </p>
        <button
          type="button"
          onClick={() => query.refetch()}
          className="mt-4 rounded-[6px] bg-ledger-ink px-4 py-2 text-sm font-semibold text-[#F4F1E8]"
        >
          {t("operationalOverview.retry")}
        </button>
      </div>
    );
  }

  if (!query.data) return null;
  return (
    <div className={query.isFetching ? "opacity-70 transition-opacity" : "transition-opacity"}>
      <OperationalHourlyContent data={query.data} sections={sections} />
    </div>
  );
}
