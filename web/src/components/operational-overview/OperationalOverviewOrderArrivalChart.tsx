"use client";

import { memo, useEffect, useMemo, useState } from "react";
import {
  buildBubbleOption,
  buildStackedBlockBarOption,
} from "@/components/operational-overview/operationalOverviewChartOptions";
import { seriesColor } from "@/components/operational-overview/operationalArrivalChartColors";
import EChart from "@/components/kpi/charts/EChart";
import type { OperationalOverviewOrderArrivalProfile } from "@/types/operational-overview";
import { useTranslation } from "@/i18n/LanguageProvider";

type OperationalOverviewOrderArrivalChartProps = {
  orderArrival: OperationalOverviewOrderArrivalProfile;
  resolveStatusLabel: (status: string) => string;
};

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

  return (
    <div className="mb-5 overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-[#1c2030] via-[#151821] to-[#101218] p-4 shadow-xl shadow-black/30 sm:p-5">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <h3 className="font-display text-base font-bold uppercase tracking-wide text-white">
          {t("operationalOverview.orderArrivalTitle")}
        </h3>

        <label className="flex flex-col gap-1 text-xs text-quick-gray-light">
          {t("operationalOverview.orderArrivalDateFilter")}
          <select
            value={selectedDate}
            onChange={(event) => setSelectedDate(event.target.value)}
            disabled={orderArrival.availableDates.length === 0}
            className="rounded-lg border border-white/15 bg-[#12151c] px-3 py-2 text-sm text-white outline-none focus:border-quick-yellow/50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {orderArrival.availableDates.length === 0 ? (
              <option value="">{t("operationalOverview.orderArrivalByHourEmpty")}</option>
            ) : (
              orderArrival.availableDates.map((date) => (
                <option key={date} value={date}>
                  {date}
                </option>
              ))
            )}
          </select>
        </label>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-quick-gray-light">
            {t("operationalOverview.orderArrivalByDateTitle")}
          </p>
          <EChart option={byDateOption} height={320} />
        </div>

        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-quick-gray-light">
            {t("operationalOverview.orderArrivalByHourTitle")}
            {selectedDate ? ` · ${selectedDate}` : ""}
          </p>
          <EChart option={byHourOption} height={320} />
        </div>
      </div>
    </div>
  );
}

export default memo(OperationalOverviewOrderArrivalChartInner);
