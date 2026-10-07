"use client";

import { memo, useEffect, useMemo, useState, type ReactNode } from "react";
import { CalendarDays } from "lucide-react";
import {
  buildBubbleOption,
  buildStackedBlockBarOption,
} from "@/components/operational-overview/operationalOverviewChartOptions";
import { seriesColor } from "@/components/operational-overview/operationalArrivalChartColors";
import EChart from "@/components/kpi/charts/EChart";
import { ChartCard } from "@/components/kpi/charts/ChartCard";
import type { OperationalOverviewOrderArrivalProfile } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewOrderArrivalChartProps = {
  orderArrival: OperationalOverviewOrderArrivalProfile;
  resolveStatusLabel: (status: string) => string;
};

function DateSelect({
  label,
  value,
  dates,
  emptyLabel,
  onChange,
}: {
  label: string;
  value: string;
  dates: string[];
  emptyLabel: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="inline-flex items-center gap-2 text-[11.5px] text-ledger-ink-2">
      <CalendarDays className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden />
      {label}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={dates.length === 0}
        className="rounded-[6px] border border-ledger-rule bg-ledger-surface px-2 py-1 text-[11.5px] text-ledger-ink outline-none focus:border-ledger-ink disabled:cursor-not-allowed disabled:opacity-50"
      >
        {dates.length === 0 ? (
          <option value="">{emptyLabel}</option>
        ) : (
          dates.map((date) => (
            <option key={date} value={date}>
              {date}
            </option>
          ))
        )}
      </select>
    </label>
  );
}

function ChartPair({
  left,
  right,
}: {
  left: ReactNode;
  right: ReactNode;
}) {
  return (
    <div className="mb-5 grid grid-cols-1 gap-4 xl:grid-cols-2">
      {left}
      <div className="xl:border-l xl:border-ledger-rule-soft xl:pl-4">{right}</div>
    </div>
  );
}

function OperationalOverviewOrderArrivalChartInner({
  orderArrival,
  resolveStatusLabel,
}: OperationalOverviewOrderArrivalChartProps) {
  const { t } = useTranslation();
  const defaultDate = orderArrival.availableDates.at(-1) ?? "";
  const [selectedDate, setSelectedDate] = useState(defaultDate);

  useEffect(() => {
    if (!orderArrival.availableDates.includes(selectedDate)) {
      setSelectedDate(defaultDate);
    }
  }, [defaultDate, orderArrival.availableDates, selectedDate]);

  const hourlyDataset = useMemo(
    () => (selectedDate ? orderArrival.byHourByDate[selectedDate] : undefined),
    [orderArrival.byHourByDate, selectedDate],
  );

  const axisName = t("operationalOverview.orderArrivalAxis");

  const byDateOption = useMemo(
    () =>
      buildStackedBlockBarOption(
        orderArrival.byDate,
        resolveStatusLabel,
        seriesColor,
        t("operationalOverview.orderArrivalByDateEmpty"),
        axisName,
        orderArrival.byDate.categories.length > 8 ? 35 : 0,
      ),
    [orderArrival.byDate, resolveStatusLabel, t, axisName],
  );

  const byHourOption = useMemo(
    () =>
      buildBubbleOption(
        hourlyDataset ?? { categories: [], series: [] },
        resolveStatusLabel,
        seriesColor,
        t("operationalOverview.orderArrivalByHourEmpty"),
        axisName,
      ),
    [hourlyDataset, resolveStatusLabel, t, axisName],
  );

  const hourLabel = selectedDate
    ? `${t("operationalOverview.orderArrivalByHourTitle")} · ${selectedDate}`
    : t("operationalOverview.orderArrivalByHourTitle");

  return (
    <ChartPair
      left={
        <ChartCard
          title={t("operationalOverview.orderArrivalTitle")}
          subtitle={t("operationalOverview.orderArrivalByDateTitle")}
          exportFilename="warehouse-order-arrivals-by-date"
          height={320}
          className="h-full"
        >
          <EChart option={byDateOption} height={320} />
        </ChartCard>
      }
      right={
        <ChartCard
          title={hourLabel}
          subtitle={t("operationalOverview.orderArrivalSubtitle")}
          headerExtra={
            <DateSelect
              label={t("operationalOverview.orderArrivalDateFilter")}
              value={selectedDate}
              dates={orderArrival.availableDates}
              emptyLabel={t("operationalOverview.orderArrivalByHourEmpty")}
              onChange={setSelectedDate}
            />
          }
          exportFilename="warehouse-order-arrivals-by-hour"
          height={320}
          className="h-full"
        >
          <EChart option={byHourOption} height={320} />
        </ChartCard>
      }
    />
  );
}

export default memo(OperationalOverviewOrderArrivalChartInner);
