"use client";

import { useQuery } from "@tanstack/react-query";
import { getOperationalOverviewHourly } from "@/features/warehouse/api/overview";
import { BlockSkeleton, ErrorState } from "@/shared/ui/state-message";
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

      <SectionHeading title={t("operationalOverview.hourly.priorityTitle")} />
      <OperationalHourlyPriority priority={data.priority} board={data.priorityBoard} />

      <div className="mt-8">
        <OperationalHourlyChart data={data} />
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
    queryFn: ({ signal }) => getOperationalOverviewHourly(client, signal),
    enabled,
    staleTime: 60_000,
    refetchInterval: 5 * 60_000,
  });

  if (query.isLoading && !query.data) return <BlockSkeleton />;

  if (query.error && !query.data) {
    return (
      <ErrorState
        title={t("operationalOverview.hourly.loadError")}
        detail={query.error instanceof Error ? query.error.message : t("operationalOverview.hourly.loadError")}
        retryLabel={t("operationalOverview.retry")}
        onRetry={() => void query.refetch()}
      />
    );
  }

  if (!query.data) return null;
  return (
    <div className={query.isFetching ? "opacity-70 transition-opacity" : "transition-opacity"}>
      <OperationalHourlyContent data={query.data} sections={sections} />
    </div>
  );
}
