"use client";

import { memo, useEffect, useMemo, useState } from "react";
import { CalendarDays } from "lucide-react";
import {
  buildBubbleOption,
  buildStackedBlockBarOption,
} from "@/components/operational-overview/operationalOverviewChartOptions";
import { seriesColor } from "@/components/operational-overview/operationalArrivalChartColors";
import EChart from "@/components/kpi/charts/EChart";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import type { OperationalOverviewPickingProfile } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewPickingChartProps = {
  pickingHourly: OperationalOverviewPickingProfile;
};

function OperationalOverviewPickingChartInner({
  pickingHourly,
}: OperationalOverviewPickingChartProps) {
  const { t } = useTranslation();

  const defaultDate = useMemo(() => {
    if (pickingHourly.availableDates.includes(pickingHourly.date)) {
      return pickingHourly.date;
    }
    return pickingHourly.availableDates.at(-1) ?? "";
  }, [pickingHourly.availableDates, pickingHourly.date]);

  const [selectedDate, setSelectedDate] = useState(defaultDate);

  useEffect(() => {
    if (!pickingHourly.availableDates.includes(selectedDate)) {
      setSelectedDate(defaultDate);
    }
  }, [defaultDate, pickingHourly.availableDates, selectedDate]);

  const resolveSeriesLabel = (key: string) => {
    if (key === "PICKING_START") return t("operationalOverview.pickingStartSeries");
    if (key === "PICKING_FINISH") return t("operationalOverview.pickingFinishSeries");
    return key;
  };

  const hourlyDataset = useMemo(
    () => (selectedDate ? pickingHourly.byHourByDate[selectedDate] : undefined),
    [pickingHourly.byHourByDate, selectedDate],
  );

  const axisName = t("operationalOverview.pickingHourlyAxis");

  const byDateOption = useMemo(
    () =>
      buildStackedBlockBarOption(
        pickingHourly.byDate,
        resolveSeriesLabel,
        seriesColor,
        t("operationalOverview.pickingHourlyEmpty"),
        axisName,
        pickingHourly.byDate.categories.length > 8 ? 35 : 0,
        false,
      ),
    [pickingHourly.byDate, t, axisName],
  );

  const byHourOption = useMemo(
    () =>
      buildBubbleOption(
        hourlyDataset ?? { categories: [], series: [] },
        resolveSeriesLabel,
        seriesColor,
        t("operationalOverview.pickingByHourEmpty"),
        axisName,
      ),
    [hourlyDataset, t, axisName],
  );

  const hourLabel = selectedDate
    ? `${t("operationalOverview.pickingByHourTitle")} · ${selectedDate}`
    : t("operationalOverview.pickingByHourTitle");

  return (
    <div className="mb-5 grid grid-cols-1 gap-4 xl:grid-cols-2">
      <ChartCard
        title={t("operationalOverview.pickingHourlyTitle")}
        subtitle={t("operationalOverview.pickingByDateTitle")}
        exportFilename="warehouse-picking-by-date"
        height={320}
        className="h-full"
      >
        <EChart option={byDateOption} height={320} />
      </ChartCard>
      <div className="xl:border-l xl:border-ledger-rule-soft xl:pl-4">
        <ChartCard
          title={hourLabel}
          subtitle={t("operationalOverview.pickingHourlySubtitle")}
          headerExtra={
            <label className="inline-flex items-center gap-2 text-[11.5px] text-ledger-ink-2">
              <CalendarDays className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden />
              {t("operationalOverview.pickingDateFilter")}
              <select
                value={selectedDate}
                onChange={(event) => setSelectedDate(event.target.value)}
                disabled={pickingHourly.availableDates.length === 0}
                className="rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1 text-[11.5px] text-ledger-ink outline-none focus:border-ledger-ink disabled:cursor-not-allowed disabled:opacity-50"
              >
                {pickingHourly.availableDates.length === 0 ? (
                  <option value="">{t("operationalOverview.pickingByHourEmpty")}</option>
                ) : (
                  pickingHourly.availableDates.map((date) => (
                    <option key={date} value={date}>
                      {date}
                    </option>
                  ))
                )}
              </select>
            </label>
          }
          exportFilename="warehouse-picking-by-hour"
          height={320}
          className="h-full"
        >
          <EChart option={byHourOption} height={320} />
        </ChartCard>
      </div>
    </div>
  );
}

export default memo(OperationalOverviewPickingChartInner);
